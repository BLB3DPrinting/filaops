# Production receipt integrity • 17 December 2026

Brandan approved “targeted changes to FilaOps Core for these two defects, using an isolated development branch and the disposable lab for verification.” He answered “yes.”

The initial scope covered fulfillment quantity persistence and QC receipt, plus propagation of inventory errors during operation completion. It excluded shop data, deployments, schema changes, commits, pushes and merges.

1. Save validated print counts. Serialize completion and QC. Hold unknown quantities. Prevent premature shipment on a shortage.
2. Stop the completion flow if the inventory service fails. Let the transaction owner roll back.
3. Adjust printed test fixtures and add Core regressions. Verify the isolated branch against the original test inputs, including a failure after receipt and a retry.
4. Record results and pending decisions in the report.

Done requires 22 received for 22 accepted, no receipt for zero good, no duplicate receipt, and no partial closure after an inventory failure.

## Owner authorization for review

“I authorize the commit, push, pull request, and review workflow for the existing receipt integrity corrections.”

Use only `blb3d-automation`. Verify both Git and the GitHub CLI, reconcile the six files with current `main`, rerun the isolated and Core checks, and open a draft pull request. Triage the checks and automated reviews, fix actionable findings, and record the outcome. Leave the merge decision with the owner. No deployment or production writes.

## Review follow-up

1. Reproduce the sibling-order finding in #1134 with both QC sequences and the shared production completion service.
2. Check readiness across the sales order. Every linked production order must finish and meet its own quantity before automatic release. Leave explicit shortage acceptance to the sales order close-short workflow.
3. Verify that a full second receipt still releases a fully supplied order and that intentional close-short records the adjusted quantities. Keep dependency maintenance separate from this receipt change.

## Sales order locking and status review

1. Reproduce the second review's lock ordering, stale sales data and invalid shipping transitions. Exercise QC, individual operations and bulk production receipts against disposable PostgreSQL.
2. Acquire the parent sales lock before posting a receipt journal, in the same order as shipping. Refresh the locked sale before synchronizing and share the allowed shipping transitions across completion paths.
3. Verify that receipt failures still roll back and that held, cancelled and shipped orders keep their status. Rerun the receipt checks and record every review response.
