# Kickoff: frontend dependency audit fails on new advisories

On 2026-12-01 the required check `ci/circleci: core-dependency-audit` failed
on a documentation-only pull request. Its "Audit JavaScript dependencies" step
blocks on critical and high findings, and three had been published against
packages already on `main`: `cross-spawn` (critical), `react-router` and
`react-router-dom` (high).

Asked whether to lift the work freeze for a separate pull request onto `main`
that updates those packages, the owner answered: "Yes, fix it".

Done: a draft pull request onto `main` after which the audit step reports no
critical or high finding, with the frontend build and unit tests passing. No
new entry in `package.json`.
