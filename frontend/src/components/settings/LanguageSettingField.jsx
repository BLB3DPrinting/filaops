import { useTranslation } from "react-i18next";
import LanguageSelect from "./LanguageSelect";
import { setDevLanguage } from "../../i18n";
import {
  PSEUDO_LANGUAGE,
  languageForLocale,
  localeForLanguage,
} from "../../i18n/languages";

/**
 * The company's interface language, in Settings > Regional Settings.
 *
 * It is stored as the company locale (company_settings.locale), the same
 * field as Number & Date Format, so it needs no setting of its own: choosing
 * a language keeps the current locale when it already belongs to that
 * language and otherwise picks the language's default locale. It is saved
 * with the rest of the form.
 *
 * In development builds the en-XA pseudo-locale is also listed; choosing it
 * only previews it in this browser and is never saved.
 *
 * Props: locale (the form's current locale), onLocaleChange(nextLocale).
 */
export default function LanguageSettingField({ locale, onLocaleChange }) {
  const { t, i18n } = useTranslation("settings");
  const value =
    i18n.language === PSEUDO_LANGUAGE ? PSEUDO_LANGUAGE : languageForLocale(locale);

  const handleChange = (code) => {
    if (code === PSEUDO_LANGUAGE) {
      setDevLanguage(code, locale);
      return;
    }
    setDevLanguage(null, locale);
    const next = localeForLanguage(code, locale);
    if (next !== locale) onLocaleChange(next);
  };

  return (
    <div>
      <label
        htmlFor="company-language"
        className="block text-sm font-medium text-gray-300 mb-1"
      >
        {t("regional.language")}
      </label>
      <LanguageSelect
        id="company-language"
        value={value}
        onChange={handleChange}
        className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
      />
      <p className="text-xs text-gray-500 mt-1">{t("regional.languageHelp")}</p>
    </div>
  );
}
