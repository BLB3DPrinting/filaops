import { useTranslation } from "react-i18next";
import { DEV_LOCALES_ENABLED } from "../../i18n";
import { languageOptions } from "../../i18n/languages";

/**
 * The interface-language picker, shared by First-Run Setup and Settings.
 *
 * Lists only shipped languages (English for now); development and test
 * builds also list the en-XA pseudo-locale. Each language is shown in its own
 * name. The caller decides what a choice writes: today that is the company
 * locale (company_settings.locale), through localeForLanguage().
 */
export default function LanguageSelect({ id, value, onChange, className, style }) {
  const { t } = useTranslation("common");
  const options = languageOptions({ includeDev: DEV_LOCALES_ENABLED });
  return (
    <select
      id={id}
      name="language"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={className}
      style={style}
      aria-label={t("language.label")}
    >
      {options.map((lang) => (
        <option key={lang.code} value={lang.code} lang={lang.code}>
          {lang.label}
        </option>
      ))}
    </select>
  );
}
