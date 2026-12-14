import { useState } from "react";
import { useTranslation } from "react-i18next";
import LanguageSelect from "../settings/LanguageSelect";
import { languageForLocale, localeForLanguage } from "../../i18n/languages";
import i18n from "../../i18n";

/**
 * First-Run Setup, step 1: pick the interface language.
 *
 * The choice switches the wizard's language at once and is saved as the
 * company locale (company_settings.locale) with the account step, so no new
 * setting is needed. Only shipped languages are offered (English for now), so
 * the step exists before translations do.
 *
 * Props:
 *   locale    the wizard's current locale value (e.g. "en-US")
 *   onContinue(locale)  called with the locale to carry into the account step
 */
export default function LanguageStep({ locale, onContinue }) {
  const { t } = useTranslation("onboarding");
  const [language, setLanguage] = useState(
    () => i18n.language || languageForLocale(locale),
  );

  const handleChange = (code) => {
    setLanguage(code);
    i18n.changeLanguage(code);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    onContinue(localeForLanguage(language, locale));
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label
          htmlFor="onboarding-language"
          className="block text-sm font-medium mb-1"
          style={{ color: "var(--text-secondary)" }}
        >
          {t("language.label")}
        </label>
        <LanguageSelect
          id="onboarding-language"
          value={language}
          onChange={handleChange}
          className="w-full px-3 py-2 rounded-lg focus:outline-none transition-all"
          style={{
            backgroundColor: "var(--bg-secondary)",
            border: "1px solid var(--border-subtle)",
            color: "var(--text-primary)",
          }}
        />
        <p className="text-xs mt-2" style={{ color: "var(--text-muted)" }}>
          {t("language.help")}
        </p>
      </div>
      <button
        type="submit"
        className="w-full py-3 rounded-lg font-medium transition-colors"
        style={{
          background: "linear-gradient(90deg, var(--primary), var(--primary-light))",
          color: "white",
        }}
      >
        {t("language.continue")}
      </button>
    </form>
  );
}
