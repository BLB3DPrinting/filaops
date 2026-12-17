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

[The second review](https://github.com/BLB3DPrinting/filaops/pull/1134#pullrequestreview-6398393308) raised three issues. The review session replied on each thread after pushing `1f4fa9cf` and verified that all three were resolved.

- [Lock order](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4968356942) — QC, individual operations and bulk completion now lock the sale before posting a receipt journal, matching shipping.
- [Shipping eligibility](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4968357500) — QC and completion only release pending, confirmed or in-production sales orders.
- [Stale sales data](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4968357964) — status synchronization refreshes the locked sale before acting on its status.

[The third review](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4968431049) identified an earlier journal posting during scrap. [The reply on `7fec1a64`](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4968533261) documented the earlier sales lock, the separate guard for receipts without scrap and the replacement-order regression. The session resolved that thread. [CodeRabbit confirmed the fix](https://github.com/BLB3DPrinting/filaops/pull/1134#discussion_r4968605578). All five threads have replies and are resolved.

The owner requested that the dependency blocker stay separate. [The earlier audit](https://app.circleci.com/workflow/fc7dfe30-c502-4b1c-92a0-7d11ce9cb8eb/job/f419f287-f573-4c8f-b40f-ac6902a6f86b) passed for Python but blocked on Vite 8.3.5. [Dependency PR #1132](https://github.com/BLB3DPrinting/filaops/pull/1132) landed separately on `main` at `3553f9b2` with Vite 8.4.1. Rebasing the first three commits preserved all three patches and all nine file hashes. [The audit passed on the rebased branch](https://app.circleci.com/workflow/206ff08a-08fd-4911-ad64-a5663ec21b2e/job/5fa87751-3133-4556-8562-4e447b828628). The PR has no frontend or dependency changes.

GitHub dismissed the approval of `1f4fa9cf` when the rebased branch was pushed. The branch rules require one current approval. The owner retains the merge decision.

## Pending for the board

The first session could not reach the board. The review session read the private board and its open notes on retry. The session row editor requires ArtifactData, unavailable here, and the visible note form posts as the owner. Items 1, 2, 5 and 6 are pending. Before posting, check for each reference using `docs/reports/2026-12-17-receipt-integrity.md` and the item number. Both fault entries were verified in the register after a reload.

1. Receipt integrity front, waiting-owner. PR #1134 on `codex/spooly-receipt-integrity` corrects QC quantities, rollback on failed receipts and premature release of sales orders. Dependency PR #1132 landed separately. Check the latest CI and approval state before the owner decides whether to merge. No deployment is authorized.
2. Operations note. Existing printed records with no trustworthy output counts need reconciliation before QC. Determine the actual quantities from independent evidence. No automated backfill is included.
3. Posted on 2026-12-17 by `codex-receipt-integrity-20261217-1737` as fault F-131, fix in review. QC received the ordered quantity for a short run. The controlled rerun received the 22 good units out of 24 ordered. Keep the regression active for release verification.
4. Posted on 2026-12-17 by `codex-receipt-integrity-20261217-1737` as fault F-132, fix in review. Completion continued after an inventory posting failure. The controlled rerun rolled back both simulated failures and posted once on retry. Keep the regression active for release verification.
5. Unit rebuild note. PR #1134 compares good and ordered counts in each production order's existing unit. When integrating unit changes, keep those counts comparable and rerun the QC and sales close-short tests. A surplus on one order must not cover a shortage on another.
6. CI and releases note. PR #1134 passed the dependency audit after rebasing onto `main` with #1132. The earlier Vite failure was on the previous lockfile. Keep the audit enabled for release verification.

## Local checks

- Core isolated receipt unit tests — 8 passed with 119 warnings. No database connection required.
- Compose isolation and staged collection — passed, 20 tests collected.
- Git whitespace check — passed.
- Patched PostgreSQL suite - 19 passed, 1 expected skip, 122 warnings in 6.18 seconds. QC received 22 of 24. Both simulated posting failures rolled back. Retry and concurrent submissions each produced one receipt.
- Database restore - passed. One synthetic order, one receipt and one journal matched. Data hash 210c5cd221e5f6987f1628985c56a6fc00d4a20d56ab75de7592c0198c6c16ce. Uploads and instance configuration were outside this run.
- Review rerun of the same disposable suite — 19 passed, one expected compatibility skip for an older Core without batching. The fresh restore matched one order, one receipt and one journal, with source and restored data both hashing to `6a16fffb38c57fd86054881077ed5f3cf13ae9a50a7c65cdf0e9732730049ccc`.
- Core fulfillment endpoints, operation services, scheduling, receipt and journal tests on Windows with disposable PostgreSQL 16 — 382 passed, including the eight isolated cases above. Expanding to sales, production, status synchronization and close-short gave 880 passes, including the six new regressions.
- Seven second-review regressions failed before the fix and passed after it. Three verified SQL lock order, three checked that QC preserved cancelled, held and shipped statuses, and one checked a cached order against a newer cancellation. The expanded Windows suite including inventory and transaction services passed 1,061 tests in 35.60 seconds.
- The scrap regression failed before the earlier lock and passed after it. The final Windows run included the scrap service tests and passed 1,078 tests in 35.11 seconds.
- Eight additional concurrency checks passed on disposable PostgreSQL 16 with the application's session settings. QC through both a direct link and a legacy quote, operation completion, a skipped final operation and bulk completion waited on a locked sale while the other session took the journal number lock. Each preserved the other session's change and posted one receipt and one journal. Full scrap preserved a hold and created one replacement, one journal and no receipt. Simultaneous sibling QC released a fully supplied sale exactly once and held a short sale.
- Ruff, backend compilation and version parity — passed.
- Repository guardrail, workflow, audit and version tests — 32 passed. The 14 blocked-string gate tests passed in Ubuntu after the Windows runner sent a Windows path to Linux Bash.

## Status checks

All eight required checks passed on the [last code commit](https://github.com/BLB3DPrinting/filaops/commit/7fec1a6403e9f50c49f34865eee4b144275feea2). The Python analysis that returned an unknown error on `23da281e` succeeded on subsequent pushes. There were no check annotations. The [PR checks](https://github.com/BLB3DPrinting/filaops/pull/1134/checks) show the latest results, including any report-only updates.

| Check | Result |
| --- | --- |
| CodeQL | Passed |
| CodeRabbit | Passed, no new findings |
| ci/circleci: codeql-javascript-typescript | Passed |
| ci/circleci: codeql-python | Passed |
| ci/circleci: codeql-upload | Passed |
| ci/circleci: core-backend-static | Passed |
| ci/circleci: core-backend-tests | Passed, 8,159 passed and 7 skipped |
| ci/circleci: core-blocked-strings | Passed |
| ci/circleci: core-dependency-audit | Passed, 3 moderate npm findings were informational |
| ci/circleci: core-diff | Passed |
| ci/circleci: core-frontend-build | Passed |
| ci/circleci: core-frontend-unit | Passed, 1,020 tests in 109 files |
| ci/circleci: core-guardrails | Passed |
| ci/circleci: core-pro-guard | Passed |
| ci/circleci: core-version-parity | Passed |
| auto-merge | Skipped, Dependabot only |
