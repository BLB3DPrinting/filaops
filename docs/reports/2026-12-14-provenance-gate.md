# Report: provenance CI gate (CR-8)

Permission mode: auto (Claude Code cloud session, coordination project thread
"Add provenance CI gate"). Kickoff: `docs/kickoffs/2026-12-14-provenance-gate.md`.

## Recap

FilaOps is rebuilding some features clean-room. This PR adds a CI check that
stops any change under `backend/`, `frontend/`, `install/` or `scripts/` from
naming the third-party fork or the LLM endpoints listed in clean-room rule 2.
Nothing in the product changes.

## What changed

| File | Change |
| --- | --- |
| `scripts/ci/check-provenance.sh` | New. Scans files changed in `BASE...HEAD` (default `origin/main`), or every tracked file with `--all`. Checks path and contents, case-insensitive fixed strings. Exit 0 clean, 1 match, 2 could not run (git error, missing, empty or unreadable pattern file, a selected file missing or unreadable). Prints file and line number, not the matched text. |
| `scripts/ci/provenance-patterns.txt` | New. The six strings of rule 2 (the rule lists the fork name in two cases; matching ignores case, so one line covers both). The gate skips this file. |
| `scripts/ci/test_check_provenance.py` | New. 14 tests in a throwaway git repo: clean pass, every string in every scanned directory, case, path names, out-of-scope paths (`docs/kickoffs/`, `docs/reports/`, root), the pattern file skipped, deletions, `--all`, and fail-closed cases (bad base, missing pattern file, pattern file with only comments, selected file missing from the working tree), plus this repository is clean. It reads the strings from the pattern file, so it holds none itself. |
| `.circleci/config.yml` | New `core-provenance` job in the `core-ci` workflow; `core-guardrails` also runs the new tests. |
| `.github/workflows/core-ci.yml` | Same job and test, mirrored for when Actions is back. |
| `scripts/ci/test_workflow_hardening.py` | New test that both CI configs run the gate and its tests. |
| `.github/pull_request_template.md` | Checklist line from rule 4. |

Decisions made in this session (OWNER-UNCONFIRMED):

- On `main` the job scans the whole tree, since a push to `main` has no diff
  against `origin/main`. The tree is clean today (1,256 files in scope).
- The job is not added to the `requires` of the build and test jobs, so a
  provenance failure does not hide other results.
- The main ruleset pins required checks to the GitHub Actions app, so
  `ci/circleci: core-provenance` is informational until the owner adds it to
  the ruleset (see "For the owner").

## Local checks

- `python -m unittest scripts.ci.test_guardrail_policy scripts.ci.test_workflow_hardening scripts.ci.test_audit_severity scripts.ci.test_check_provenance`: 37 tests, OK (after the review fixes).
- `bash scripts/ci/check-provenance.sh --all`: clean, 1,256 files in scope.
- An early draft of the script named the plan in its own header comment, and
  the repository-clean test caught it; the header was reworded.
- YAML of both CI files parses; `git diff --check` clean.

## Review findings

CodeRabbit ran on cfa81e1: 2 findings (both Minor, inline; the review body
holds no outside-diff findings). Both applied in the follow-up commit.

1. `check-provenance.sh` line 68, a tracked file selected by `--all` but
   missing from the working tree was counted and could report clean. Now exit
   2. Test: `test_selected_file_missing_from_worktree_fails_closed`.
   Draft reply: "Applied: a selected file that is missing or not a regular
   file now exits 2; committed deletions are still excluded by
   `--diff-filter`. Covered by a new test."
2. `check-provenance.sh` line 34, `|| true` on the pattern pipeline could
   accept a partial list. Replaced with one `awk` that succeeds on empty
   output and exits 2 on a read error; the empty-list check stays. Test:
   `test_pattern_file_with_only_comments_fails_closed`.
   Draft reply: "Applied: the filter is a single awk with no error
   suppression; a read error exits 2 and the empty-list check is kept."

## For the owner

1. Merge when CI is green.
2. To make the gate blocking, add `ci/circleci: core-provenance` as a required
   check on `main`, the same way as the other CircleCI checks once the ruleset
   moves off the Actions app.
3. The ecosystem repo needs the same gate (the merged plan says "Core +
   ecosystem"). Separate PR, not started.

## Status checks

Filled in after CI runs on the pull request.
