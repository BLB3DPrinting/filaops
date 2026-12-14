# Kickoff: blocked-strings CI gate

## What the owner asked for

On 2026-12-14 the owner approved adding a CI check that stops changed source
files from containing strings on a list the maintainers keep. Later the same
day he chose to keep the list itself out of this public repository.

## What done looks like

- `scripts/ci/check-blocked-strings.sh --patterns FILE [BASE | --all]`
  scans files changed in `BASE...HEAD` (default `origin/main`), or every
  tracked file, under `backend/`, `frontend/`, `install/` and `scripts/`. It
  checks paths and contents, case-insensitively, and fails closed when it
  cannot run. It reports file and line, never the matched text.
- A `core-blocked-strings` CircleCI job reads the list from the
  `blocked-strings` context (`BLOCKED_STRINGS_B64`), mirrored in the Actions
  `core-ci` workflow with a repository secret. On `main` it scans the tree.
  Like `codeql-upload`, it is not scheduled for pull requests from forks,
  which can't receive the context.
- Tests with made-up strings in `scripts/ci/test_check_blocked_strings.py`,
  run by `core-guardrails`, and a wiring test in `test_workflow_hardening.py`
  that also checks no list file is committed.
- PR template line: "No code copied from outside sources".
