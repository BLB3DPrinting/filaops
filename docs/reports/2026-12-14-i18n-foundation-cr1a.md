# Report: translation foundation (CR-1a)

Permission mode: auto (cloud session, Claude Code, coordination project
thread "Add translation foundation to Core"). Kickoff:
`docs/kickoffs/2026-12-14-i18n-foundation-cr1a.md`. Branch
`claude/project-thread-luxn48` from `main` at d18a3f0.

## Recap

Core's screens can now be translated. English is still the only language, and
nothing a user sees in English has changed except one new first step in setup
("Select your language") and one new "Language" field under Settings >
Regional Settings. Both save to the company's existing locale setting, so
there is no database change. Developers get a fake "en-XA" language that
shows any English text someone forgot to convert, and a lint rule that stops
new hard-coded text in the screens already converted.

## What changed

| Area | Change |
| --- | --- |
| Library | `i18next` 27.1.1 and `react-i18next` 18.0.1, exact pins, both published more than 30 days ago (supply-chain rule; the newest releases were 3 and 25 days old). No install scripts; one transitive package (`html-parse-stringify`). Owner decision D1 is the approval for these two manifest entries. Lockfile changed only by the three new packages. |
| Setup | `src/i18n/`: init (bundled resources, synchronous), `languages.js` (shipped list, company locale to language), `pseudo.js` (en-XA), `locales/en/*.json` (namespaces common, nav, auth, settings, onboarding). Loaded by `main.jsx`, the Vitest setup and Storybook. `LocaleContext` switches the language when the company locale loads or changes. |
| Shell | `AdminLayout.jsx`, `nav/navConfig.js` (labels became `labelKey`), `Breadcrumbs.jsx` (labels from the `nav` namespace; `ROUTE_LABELS` now reads the English JSON), `SecurityBadge.jsx`. |
| Sign-in | `AdminLogin.jsx`, `ForgotPassword.jsx`, `ResetPassword.jsx` (namespace `auth`). |
| Settings | `AdminSettings.jsx`, `LicenseSection.jsx`, `QualitySettingsSection.jsx`, `SerialNumberSettingsSection.jsx` (namespace `settings`), plus the new `LanguageSettingField.jsx`. |
| First-Run Setup | New step 1, `components/onboarding/LanguageStep.jsx`. The wizard is now 9 steps. The choice is saved as `company_settings.locale` with the account step's existing settings PATCH. |
| Ratchet | `eslint-rules/no-literal-string.js` (local rule, no new plugin, so no dependency approval needed) and `eslint-rules/i18n-converted-paths.js`. Error in listed paths, off elsewhere. `npm run lint:i18n-report` shows literals left in other screens. |
| Docs | New `docs/TRANSLATIONS.md` (developer guide; notes that backend messages stay English). `FIRST-RUN-SETUP.md`, `user-guide/first-day.md` and `user-guide/installation.md` renumbered for the new step. |

## Decisions made in this session (OWNER-UNCONFIRMED)

1. **The interface language follows the company locale.** `en-US`, `en-GB`
   etc. give English; a locale whose language does not ship (for example
   `fr-CA`) also gives English. When French ships, a company set to `fr-CA`
   would see French automatically. The per-user preference (CR-1b) will sit in
   front of this.
2. **Language and locale share one field.** Choosing a language keeps the
   current locale when it already belongs to that language, otherwise it
   picks the language's default (English: `en-US`). With English only, the
   new selectors change nothing stored.
3. **The lint rule is off, not warn, in unconverted paths.** v4-CR asked for
   warn mode there. That would add thousands of warnings and break
   `lint:ci`'s `--max-warnings 242` budget, so the warn view is a separate
   script (`lint:i18n-report`) instead.
4. **Files over the size limit.** `AdminSettings.jsx` (1,069 lines) and
   `Onboarding.jsx` (about 1,500) are over the 800-line limit for new
   responsibilities. String conversion is not a new responsibility; the two
   new features live in new modules (`LanguageSettingField.jsx`,
   `LanguageStep.jsx`) and each page only renders them (+8 and about +30
   lines). Onboarding's other steps are not converted (CR-1c).
5. **Work split.** The Settings and sign-in string conversions were done by
   two delegated sub-agents from a written brief (owner: "use what we need");
   their diffs were reviewed here and covered by the tests below.

## Evidence (local, this container)

- Unit tests: `npx vitest run --config vitest.unit.config.js`: 109 files,
  1,020 tests passed. New: `src/i18n/__tests__/languages.test.js`,
  `noLiteralString.test.js` (RuleTester cases, plus the real config erroring
  on a new literal in a converted path and ignoring unconverted ones),
  `pseudoLocale.test.jsx` (shell and Settings render in en-XA with no English
  left, with a snapshot of the visible strings, and English renders as
  before). `Onboarding.test.jsx` updated for 9 steps and the language step.
- Lint: `npm run lint:ci`: 0 errors, 241 warnings, the same count as `main`
  at d18a3f0.
- Build: `npm run build` passes. The production bundle contains no pseudo
  resources and no dev override code; only the constant `"en-XA"` and its
  unused option label remain in `languages.js`, and the selector never
  offers it (`languageOptions({ includeDev: false })`).
- Playwright smoke (`--grep smoke`, chromium project, against a local
  Postgres 16 + backend at migration 106 with `ENVIRONMENT=test` and
  `vite dev`): 14 passed (auth setup + 13 smoke tests).
- Full Playwright suite: not meaningful here. Its fixtures ask the backend
  for seed scenarios that do not exist on `main` ("Unknown scenario
  'low-stock-with-allocations'. Available: basic, empty") and for data wipes
  the test backend refuses. Failures seen in the first 41 tests were of that
  kind or in accounting page selectors, none in converted screens. Stopped
  after 41 of 285. UNVERIFIED for the rest. CircleCI does not run Playwright.

## Dependencies on other fronts

- **CR-8 provenance gate.** Plan v4-CR says the gate is wired into CI
  before CR-1 merges. That gate is another thread's work; this PR contains
  none of its seven strings (checked with grep over the diff).
- **CR-1b** (per-user language) waits for `uom-rebuild` on `main`.
- **CR-1c** (other pages) waits on the big UI branches settling.

## Pending for the board

1. Row `opcerp-response`: CR-1a in a draft PR on Core, waiting for the owner
   to review and merge. (Posted by this session if the board answered; see
   the closing message.)

## Status checks

Filled in after the push; see the pull request.
