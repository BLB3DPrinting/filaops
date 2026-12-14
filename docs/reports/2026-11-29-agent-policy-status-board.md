# Report: one way of working across sessions

Permission mode: default (desktop session, Claude Code). Kickoff:
`docs/kickoffs/2026-11-29-agent-policy-status-board.md`.

## What changed

`AGENT_POLICY.md` gains one section, "Working Across Sessions", placed after
"Non-Negotiable Workflow". It sets five steps for every session (start,
before code, finish, report, end) and six rules for the board. Nothing else in
the file changed.

The FilaOps Status Board itself was created on 2026-11-28 as a private page
with a database. Its address is not in this repository, which is public; it
is in the Core project's agent memory.

## Not in this change

- The ecosystem repository has its own agent instructions. It needs the same
  section; a session there has to add it.
- "Non-Negotiable Workflow" step 8 still speaks of an agent merging when the
  task includes merge authority. The owner's standing rule is that the human
  merges. That line was left as it is and is for the owner to settle.
- "Aeonyx Session Protocol" was left as it is. The owner said on 2026-11-28
  that Aeonyx "doesnt seem to be functioning"; whether the board replaces part
  of that protocol is his call.

## Not verified

- No session other than the one that built the board has yet read or written
  it, so the steps are untested by a second session.
- `/ship` was not run. Under this repository's permission rules a session
  cannot reply on review threads, so that part of its loop may be refused.

## Review

CodeRabbit ran on the first commit: 1 finding. A session that could not reach
the board had no way to deliver its row update and notes afterwards. Applied:
the policy now says the session writes them in its report under "Pending for
the board", tells the owner, and posts them itself when the board answers; if
it has ended, the next session on that front posts them, and the start step
tells it to look.

CodeRabbit ran again on 2026-12-01, after the owner asked for a review: 2
findings, both applied on the owner's instruction. Pending items could be
posted twice: whoever posts them now marks each one as posted in that report,
and only unmarked items are posted. A report on a branch not yet on `main`
could not be found: the closing message now names the branch and the report
path, and the start step reads the report from that branch.

CodeRabbit ran a third time, on commit `3be889f8`: 3 findings, all applied on
the owner's instruction.

- The policy asked for replies on review threads that the repository's rules
  stop a session from posting. Step 3 now says the owner posts them and the
  session drafts each one in its report.
- The Fault Register had no address. Its rule now carries the board's wording:
  the address is in the project's agent memory, or the owner gives it, and it
  is not written in this repository.
- A session that posted an item and stopped before marking it would leave it
  to be posted again. A session now checks the board for a matching note
  before posting an unmarked item, and marks it without posting if one is
  there.

Replies drafted for the owner to post on the three threads of that review:

- Line 58: "Applied: step 3 now says replies on review threads are the
  owner's to post, and the session drafts each one in its report."
- Line 77: "Applied: the Fault Register rule now says it is a private page
  like the board, with its address in the project's agent memory or given by
  the owner, and not written in this repository."
- Line 94: "Applied: before posting an unmarked item the session checks the
  board for a matching note; if one is there it marks the item and does not
  post it again."

## Follow-ups

The owner's instruction on 2026-12-01: after this round, further CodeRabbit
findings on this pull request are listed here and not fixed in it.

CodeRabbit ran a fourth time, on commit `7db95522`: 1 finding. It was first
listed here as a follow-up; the owner then said to fix it in this pull
request ("Yes, fix it", 2026-12-01), and it is applied.

- `AGENT_POLICY.md` line 100 (minor). The check for a matching note before
  posting a pending item compared note text only. A later incident that
  produced the same text as an older, closed note would have been marked as
  posted and never reached the other front. Applied: pending items are a
  numbered list, each posted item carries its reference (the report's path
  and the item's number), and the check matches on that reference. A note
  with the same wording and a different reference, or none, is a different
  note.

Reply drafted for the owner to post on that thread: "Applied: pending items
are numbered, each posted item carries the report path and its number, and
the check before posting matches on that reference, not on the wording."

No other finding is open as a follow-up.

`main` was merged into this branch on 2026-12-01 (commit `7db95522`) to bring
in the frontend lockfile update.

## Dependency fix carried in this pull request

A high advisory against `ws` (GHSA-37g9-w4hg-h9qr) was published after that
merge and failed `core-dependency-audit` here and on `main`. On the owner's
instruction ("Fix it in #1101") the fix is in this pull request, not a
separate one.

- `frontend/package-lock.json`: `ws` 8.21.3 to 8.23.1, by
  `npm audit fix --package-lock-only` with npm 11. Three lines; no other
  package moved. `frontend/package.json` is unchanged.
- `CHANGELOG.md`: one line under Unreleased, Security.
- `ws` is development-only (Storybook and the browser test runner) and is not
  in the production build.

Run locally: the CI severity gate on fresh `npm audit --json` output
(`blocking=[]`, exit 0); `npm ci`; `npm run build`;
`npm run test:unit -- --run` (102 files, 939 tests passed).

The same check then failed on its Python step: a new advisory against
`semver` 3.1.0 (GHSA-3qgw-g8j9-rcg4, fixed in 3.1.3) came back without a
severity, and the gate fails closed on those.

- `backend/requirements.txt`: `semver` 3.1.0 to 3.1.3. An existing pin moved
  by a patch release; no new entry.
- `CHANGELOG.md`: one more line under Unreleased, Security.
- The backend uses `semver` in one place, `backend/app/core/version.py`, to
  compare the running version with the latest release tag.

Run locally for this step: a lookup of 3.1.3 in the OSV advisory database
(no advisories) and the two `VersionInfo.parse` calls the backend makes,
against 3.1.3. `pip-audit` and the backend test suite were not run locally;
CI runs both.

Not run: Storybook itself and the Playwright end-to-end tests. Two moderate
advisories remain (`glob` and its `minimatch`); the gate reports them and does
not block on them.

## Status checks

On commit `3be889f8`, the last one read before this file was committed:

- `ci/circleci: core-dependency-audit`: fail. Three advisories published
  against frontend packages already on `main` (`cross-spawn`, `react-router`,
  `react-router-dom`); this pull request changes no dependency. A separate
  pull request onto `main` updates them.
- `CodeQL`: pass.
- `ci/circleci: core-backend-static`: pass.
- `ci/circleci: core-backend-tests`: pass.
- `ci/circleci: core-diff`: pass.
- `ci/circleci: core-frontend-build`: pass.
- `ci/circleci: core-frontend-unit`: pass.
- `ci/circleci: core-guardrails`: pass.
- `ci/circleci: core-pro-guard`: pass.
- `ci/circleci: core-version-parity`: pass.
- `ci/circleci: codeql-python`, `codeql-javascript-typescript`,
  `codeql-upload`: pass.
- `auto-merge`: skipped.
- CodeRabbit: ran, 3 findings (above).

On commit `7db95522`, read on 2026-12-01 while `core-backend-tests` was still
running:

- `ci/circleci: core-dependency-audit`: fail. A new high advisory against
  `ws`, a development-only frontend package that is also on `main`. Not
  fixed here.
- `ci/circleci: core-backend-tests`: pending.
- `CodeQL`, `ci/circleci: core-backend-static`, `core-diff`,
  `core-frontend-build`, `core-frontend-unit`, `core-guardrails`,
  `core-pro-guard`, `core-version-parity`, `codeql-python`,
  `codeql-javascript-typescript`, `codeql-upload`: pass.
- `auto-merge`: skipped.
- CodeRabbit: ran, 1 finding (listed under Follow-ups).

On commit `6daded9c`, which carries both dependency fixes:

- `CodeQL`, `ci/circleci: core-backend-static`, `core-backend-tests`,
  `core-dependency-audit`, `core-diff`, `core-frontend-build`,
  `core-frontend-unit`, `core-guardrails`, `core-pro-guard`,
  `core-version-parity`, `codeql-python`, `codeql-javascript-typescript`,
  `codeql-upload`: pass.
- `auto-merge`: skipped.
- CodeRabbit: did not run on that commit.

The commit that carries this file had not been checked when it was written.
