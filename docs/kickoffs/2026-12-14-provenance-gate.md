# Kickoff: provenance CI gate (CR-8)

## What the owner asked for

From the coordination project, 2026-12-14. The coordinator asked: "Start the
work that can begin now: the provenance CI gate, CR-2a and the assistant's
test set." The owner answered: "yes to all".

The spec is clean-room rule 2 of plan v4-CR, item CR-8 of the merged OPCERP
response plan (project file `reviews/2026-12-14-merged-opcerp-response-plan.md`):

- A CI check that scans changed files under `backend/`, `frontend/`,
  `install/` and `scripts/` and fails if any contains the rule's strings.
- `docs/kickoffs/`, `docs/reports/` and the check's own pattern file are
  excluded.
- It runs as a CircleCI job, since GitHub Actions is billing-locked.
- PR template line (rule 4): "Implemented from plan v4-CR spec only; no
  third-party fork code referenced."

Clean-room rule 1 applies to this session: the fork's code, branches,
commits and site are not read.

## What done looks like

- `scripts/ci/check-provenance.sh` with its strings in
  `scripts/ci/provenance-patterns.txt`, matched case-insensitively against
  path and contents. It fails closed when git or the pattern file fails.
- A `core-provenance` job in `.circleci/config.yml`, mirrored in
  `.github/workflows/core-ci.yml`. On pull requests it scans the diff against
  `origin/main`; on `main` it scans every tracked file in scope.
- Unit tests in `scripts/ci/test_check_provenance.py`, run by
  `core-guardrails`, plus a wiring test in `test_workflow_hardening.py`.
- The PR template line.
- A draft PR; the owner merges.

Not in this PR: the same gate in the ecosystem repo (the merged plan says
"Core + ecosystem"). That is a separate PR in that repo.
