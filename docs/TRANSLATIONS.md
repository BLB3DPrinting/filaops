# Translations (i18n)

FilaOps's interface text goes through [react-i18next](https://react.i18next.com/).
English is the only language that ships today. This page is for developers
adding or changing screens.

## Where things live

| Path | What |
| --- | --- |
| `frontend/src/i18n/index.js` | Sets up i18next. Imported once by `main.jsx`, the Vitest setup and Storybook. |
| `frontend/src/i18n/languages.js` | The shipped languages, and how the company locale picks one. |
| `frontend/src/i18n/locales/en/*.json` | English strings, one file per namespace: `common`, `nav`, `auth`, `settings`, `onboarding`. |
| `frontend/src/i18n/pseudo.js` | Builds the `en-XA` pseudo-locale from the English files. |
| `frontend/eslint-rules/no-literal-string.js` | The lint rule that refuses literal UI text. |
| `frontend/eslint-rules/i18n-converted-paths.js` | The ratchet: the files and folders the rule enforces. |

## Writing a screen

```jsx
import { useTranslation } from "react-i18next";

export default function Example({ count }) {
  const { t } = useTranslation("settings");
  return <p title={t("example.title")}>{t("example.items", { count })}</p>;
}
```

- Put the English text in the namespace's JSON file. Keys are nested, with
  camelCase segments; never use `.` or `:` inside a segment.
- Use interpolation (`{{name}}`) for values and `_one` / `_other` keys for
  plurals. For text that wraps elements (a link, `<strong>`), use `Trans`
  with numbered components.
- Toasts, `confirm()` text and error messages shown to the user go through
  `t()` too. Outside a component, call `i18n.t("ns:key")` at the time the
  text is needed, never at module load.
- Data is not translated: item names, codes, the currency, locale and time
  zone option lists, and anything typed by a user.
- Numbers, money and dates keep using the Regional Settings helpers
  (`lib/number.js`, `LocaleContext`). i18next does no formatting here.

## Which language is shown

The interface language follows the company locale
(`company_settings.locale`, set in First-Run Setup step 1 and in
**Settings > Regional Settings**): its language part picks a shipped
language, and anything else falls back to English. A per-user language,
stored on the server, is planned (CR-1b); it needs a migration and waits for
the unit rebuild to reach `main`.

## The en-XA pseudo-locale

`en-XA` turns every English string into accented, padded, bracketed text,
for example `Save` becomes `[Šåṽé ··]`. On an `en-XA` screen, plain English
is a string that was never extracted, and text that is cut off or wraps badly
is a layout that won't fit a longer language.

It exists only in `vite dev` and in Vitest. Production builds drop it and
never offer it. To use it while developing, open any page with `?lng=en-XA`
in the address bar, or pick it in the language list in Settings. It stays on
for that browser until you pick English again.

`src/i18n/__tests__/pseudoLocale.test.jsx` renders the app shell and the
Settings page in `en-XA` and fails on any English left over.

## The lint ratchet

`filaops/no-literal-string` reports JSX text with a letter in it, strings
rendered as JSX children (including `cond ? "a" : "b"`), and strings in
`alt`, `title`, `placeholder`, `label` and `aria-*` text attributes. It is an
error in every path listed in `i18n-converted-paths.js` and off elsewhere, so
the `lint:ci` warning budget is unchanged.

When you convert a screen, add its path to that list in the same pull
request. Never remove a path. `npm run lint:i18n-report` shows the literals
left in the screens not converted yet.

## Backend messages

API error messages and other text produced by the backend stay in English.
Translating them is not planned for now; the frontend shows them as the
server sends them.

## PRO screens

The i18next instance is shared. A PRO screen running inside Core can add its
own namespace with `i18n.addResourceBundle(language, namespace, strings)` and
follow the same language.
