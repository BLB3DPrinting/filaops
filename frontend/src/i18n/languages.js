/**
 * Which interface languages FilaOps offers, and how the company locale maps
 * to one.
 *
 * The interface language follows the company's locale setting
 * (company_settings.locale, a BCP-47 tag such as "en-US"): its language part
 * picks the interface language when that language ships, and English
 * otherwise. A per-user preference comes later and will sit in front of this.
 *
 * `en-XA` is a pseudo-locale built from the English strings. It exists only in
 * development and test builds, to show strings that were never extracted and
 * layouts that overflow. It is never offered in a production build.
 */

export const DEFAULT_LANGUAGE = "en";
export const PSEUDO_LANGUAGE = "en-XA";

/**
 * Languages that ship. Each one needs a full set of files under
 * ./locales/<code>/. `label` is the language's own name for itself, so a user
 * can find it whatever language the screen is in now.
 */
export const SHIPPED_LANGUAGES = [
  // The language's own name, shown as data in the selector, not UI text.
  { code: "en", label: "English", defaultLocale: "en-US" },
];

const PSEUDO_OPTION = {
  code: PSEUDO_LANGUAGE,
  label: "Pseudo (en-XA)",
  defaultLocale: "en-US",
};

/**
 * The languages a selector may offer. The pseudo-locale is added only when
 * `includeDev` is true, which the caller sets from the build mode.
 */
export function languageOptions({ includeDev = false } = {}) {
  return includeDev ? [...SHIPPED_LANGUAGES, PSEUDO_OPTION] : SHIPPED_LANGUAGES;
}

/** The shipped interface language for a BCP-47 locale, or English. */
export function languageForLocale(locale) {
  if (typeof locale !== "string" || !locale) return DEFAULT_LANGUAGE;
  const primary = locale.split(/[-_]/)[0].toLowerCase();
  const match = SHIPPED_LANGUAGES.find((lang) => lang.code === primary);
  return match ? match.code : DEFAULT_LANGUAGE;
}

/**
 * The locale to store when someone picks `language`. A locale that already
 * belongs to that language is kept, so picking English leaves "en-GB" alone;
 * otherwise the language's default locale is used.
 */
export function localeForLanguage(language, currentLocale) {
  const option =
    SHIPPED_LANGUAGES.find((lang) => lang.code === language) ||
    (language === PSEUDO_LANGUAGE ? PSEUDO_OPTION : null);
  if (!option) return currentLocale;
  const base = option.code.split("-")[0];
  if (typeof currentLocale === "string" && currentLocale.split(/[-_]/)[0].toLowerCase() === base) {
    return currentLocale;
  }
  return option.defaultLocale;
}
