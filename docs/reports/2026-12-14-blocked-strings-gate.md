# Report: blocked-strings CI gate

Permission mode: auto (Claude Code cloud session).
Kickoff: `docs/kickoffs/2026-12-14-blocked-strings-gate.md`.

## Recap

CI now stops a change if a source file it touches contains a string from a
private list. The list is kept in a CircleCI context, not in this repository.
Nothing in the product changes.

## What changed

| File | Change |
| --- | --- |
| `scripts/ci/check-blocked-strings.sh` | New. Exit 0 clean, 1 match, 2 could not run (no list argument, list missing, empty or unreadable, git error, a selected file missing or unreadable). Handles CRLF lists. |
| `scripts/ci/test_check_blocked_strings.py` | New. 14 tests in a throwaway repo with made-up strings: clean pass, every string in every scanned directory, output never shows the string, case, CRLF list, path names, symlink targets, out-of-scope paths, deletions, `--all`, and the fail-closed cases. |
| `.circleci/config.yml` | New `core-blocked-strings` job, context `blocked-strings`, not scheduled for `pull/<n>` branches; `core-guardrails` runs the new tests. |
| `.github/workflows/core-ci.yml` | Same job using the `BLOCKED_STRINGS_B64` secret, skipped for fork PRs and Dependabot runs (which get only Dependabot secrets); CircleCI still scans Dependabot PRs. |
| `scripts/ci/test_workflow_hardening.py` | Wiring test; asserts no list file is committed under `scripts/ci/`. |
| `.github/pull_request_template.md` | "No code copied from outside sources". |

Decisions made in this session (OWNER-UNCONFIRMED):

- The job is not in the `requires` of the build and test jobs, so a failure
  here does not hide other results.
- A same-repository branch can change the script and so could print the
  list. Only people with write access can push such a branch; fork PRs never
  get the context.

## Local checks

- `python -m unittest scripts.ci.test_guardrail_policy scripts.ci.test_workflow_hardening scripts.ci.test_audit_severity scripts.ci.test_check_blocked_strings`: OK.
- The gate with the real list (held outside the repository), `--all`: clean,
  1,255 files in scope.
- YAML of both CI files parses; `git diff --check` clean.

## Review findings

CodeRabbit on e1b86ad: 2 findings (both Minor, inline; none outside the
diff). Both applied.

1. `core-ci.yml`: Dependabot runs don't receive repository secrets, so the
   Actions job would fail on every Dependabot PR. It now skips them;
   CircleCI's job, which does get the context, still scans them.
2. `check-blocked-strings.sh`: a grep error on the path or symlink-target
   check passed as clean. Both now exit 2 on a grep error, like the content
   check. Test added for symlink-target matches.

## For the owner

1. Before this can pass, create the CircleCI context `blocked-strings` with
   `BLOCKED_STRINGS_B64` (the value and steps are in the project's private
   files, not here). Without it the job fails with a message naming the
   context.
2. To make the gate blocking, add `ci/circleci: core-blocked-strings` as a
   required check on `main`.

## Status checks

Filled in after CI runs on the pull request.
