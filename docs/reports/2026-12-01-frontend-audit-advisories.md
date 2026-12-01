# Report: frontend dependency audit fails on new advisories

Permission mode: auto (desktop session, Claude Code). Kickoff:
`docs/kickoffs/2026-12-01-frontend-audit-advisories.md`.

## What changed

`frontend/package-lock.json` only, produced by `npm audit fix
--package-lock-only` run with npm 11. `frontend/package.json` is unchanged:
every new version is inside a range it already allowed.

| Package | From | To | Ships in the web app |
| --- | --- | --- | --- |
| `react-router`, `react-router-dom` | 7.18.4 | 7.18.7 | yes |
| `cross-spawn` | 7.0.6 | 7.1.2 | no (dev) |
| `@typescript-eslint/*` (7 packages) | 8.67.0 | 8.74.0 | no (dev) |
| `minimatch` (under `typescript-estree`) | 10.2.6 | 11.0.10 | no (dev) |
| `brace-expansion` (under `typescript-estree`) | 5.0.12 | 5.1.2 | no (dev) |
| `semver` (under `typescript-estree`) | 7.8.5 | 7.8.6 | no (dev) |
| `glob` | 13.0.6 | 13.0.7 | no (dev) |
| `minimatch` (under `glob`) | 10.2.5 | 10.2.6 | no (dev) |

One package is new to the lockfile: `@isaacs/nonrecursive-glob-match` 1.1.0, a
development-only dependency that `minimatch` 11 brings in. It resolves from
the npm registry. It is not a new entry in `package.json`.

`CHANGELOG.md` gains a Security section under Unreleased.

## Checked on this computer

- The CI gate, `scripts/ci/check_audit_severity.py npm` on fresh `npm audit
  --json` output: `2 finding(s); blocking=[]; informational=['moderate']`,
  exit 0. Before the change it reported 7 findings with critical and high
  blocking.
- `npm ci` from the new lockfile, then `npm run build`: built.
- `npm run test:unit -- --run`: 102 files, 939 tests passed.
- `npm run lint`: 0 errors, 241 warnings. The warning count before the change
  was not measured.

## Not in this change

- Two moderate findings remain, `glob` and the `minimatch` copy under it. The
  gate reports them and does not block on them.

## Not verified

- The app was not opened in a browser with the new React Router. It is a patch
  step (7.18.4 to 7.18.7); the build and unit tests are the evidence.
- The Playwright end-to-end tests were not run.
- `@isaacs/nonrecursive-glob-match` was not reviewed beyond its registry
  source and its place under `minimatch`.

## Status checks

Not yet reported when this file was committed. The pull request's closing
message lists each one by name and result.
