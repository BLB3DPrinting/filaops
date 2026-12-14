/**
 * FilaOps interface translations (react-i18next).
 *
 * Import this module once, before the app renders (main.jsx does). Screens
 * then call `useTranslation(namespace)` and `t("key")`; non-component code can
 * import `i18n` from here and call `i18n.t("ns:key")`.
 *
 * Strings live in ./locales/<language>/<namespace>.json, one namespace per
 * area of the app. English is the only shipped language; see ./languages.js.
 *
 * Number, currency and date formatting is not done here. It stays with the
 * company's Regional Settings (lib/number.js and LocaleContext).
 *
 * The instance is plain i18next, so a PRO screen running inside Core can add
 * its own namespace with `i18n.addResourceBundle(lang, ns, strings)` and
 * share the current language.
 */
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import { NAMESPACES, en } from "./locales/en";
import { pseudoResources } from "./pseudo";
import {
  DEFAULT_LANGUAGE,
  PSEUDO_LANGUAGE,
  SHIPPED_LANGUAGES,
  languageForLocale,
} from "./languages";

/**
 * True in `vite dev` and in Vitest; false in every production build, where
 * the bundler drops the pseudo-locale code below.
 */
export const DEV_LOCALES_ENABLED =
  import.meta.env.DEV || import.meta.env.MODE === "test";

// Development only: force a language with ?lng=en-XA in the address bar, or
// localStorage "filaops.devLanguage". Production builds ignore both.
const DEV_OVERRIDE_KEY = "filaops.devLanguage";

function readDevOverride() {
  if (!DEV_LOCALES_ENABLED || typeof window === "undefined") return null;
  try {
    const fromUrl = new URLSearchParams(window.location.search).get("lng");
    if (fromUrl) {
      window.localStorage.setItem(DEV_OVERRIDE_KEY, fromUrl);
      return fromUrl;
    }
    return window.localStorage.getItem(DEV_OVERRIDE_KEY);
  } catch {
    return null;
  }
}

const resources = { en };
const supportedLngs = SHIPPED_LANGUAGES.map((lang) => lang.code);
if (DEV_LOCALES_ENABLED) {
  resources[PSEUDO_LANGUAGE] = pseudoResources(en);
  supportedLngs.push(PSEUDO_LANGUAGE);
}

const devOverride = readDevOverride();

i18n.use(initReactI18next).init({
  resources,
  lng: supportedLngs.includes(devOverride) ? devOverride : DEFAULT_LANGUAGE,
  fallbackLng: DEFAULT_LANGUAGE,
  supportedLngs,
  // en-XA must not collapse to "en"; keep region codes as written.
  nonExplicitSupportedLngs: false,
  load: "currentOnly",
  ns: NAMESPACES,
  defaultNS: "common",
  // Resources are bundled, so initialise synchronously: the first render
  // already has its strings.
  initAsync: false,
  interpolation: {
    // React escapes rendered text already.
    escapeValue: false,
  },
  returnNull: false,
  react: {
    useSuspense: false,
  },
});

/**
 * Development only: preview a language without saving it (the en-XA
 * pseudo-locale), or pass null to go back to the company language. Does
 * nothing in production builds.
 */
export function setDevLanguage(code, companyLocale) {
  if (!DEV_LOCALES_ENABLED || typeof window === "undefined") return;
  try {
    if (code && code !== languageForLocale(companyLocale)) {
      window.localStorage.setItem(DEV_OVERRIDE_KEY, code);
    } else {
      window.localStorage.removeItem(DEV_OVERRIDE_KEY);
    }
  } catch {
    // Storage unavailable: the switch below still applies for this page.
  }
  i18n.changeLanguage(code || languageForLocale(companyLocale));
}

/**
 * Follow the company locale (company_settings.locale). Called by
 * LocaleProvider whenever that setting loads or changes. A development
 * override, when set, wins.
 */
export function applyCompanyLocale(locale) {
  const override = readDevOverride();
  const next = supportedLngs.includes(override)
    ? override
    : languageForLocale(locale);
  if (i18n.language !== next) {
    i18n.changeLanguage(next);
  }
  if (typeof document !== "undefined") {
    document.documentElement.lang = next;
  }
}

export default i18n;
