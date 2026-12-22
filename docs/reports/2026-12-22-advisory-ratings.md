FIX MODE

# CircleCI dependency severity verification

The owner approved a separate PR to resolve missing Python audit severity from published GitHub data.
CircleCI runs the lookup. The public request includes the advisory ID only. No GitHub token is required.
The lookup runs only for missing ratings. Existing ratings cannot be downgraded. The check blocks
unknown ratings, ambiguous matches, API failures and unverified affected ranges. Review the audit
output for lower severity findings. The cache expires with the job.

The Windows test used pip-audit 2.10.1 and packaging 26.4 in an isolated environment.
The same Pillow 13.0.0 report returned exit 1 by default and exit 0 with verification enabled.
GitHub reported CVE-2026-137940 as medium. This classification does not patch the library.
Monitor the upstream advisory and update Pillow when a patched version is available.

## Pending for the board

The private board was unavailable. CI and releases should track the Pillow update and
rerun the checklist branch against updated main after owner approval and merge.
The populated 4.4.0 upgrade rehearsal and workstation checks remain release tasks.

## Review follow-up

Preserve informational ratings from audit reports. Reject info as a GitHub API severity.

## Checks before submission

- scripts.ci.test_audit_severity passed 20 tests.
- scripts.ci.test_workflow_hardening passed 10 tests.
- scripts.ci.test_guardrail_policy passed 2 tests.
- Isolated live advisory and report checks passed.
- git diff --check passed.
- CircleCI job 2323 verified the Pillow rating. CodeRabbit requested the informational rating correction. GitHub records the final rerun.
