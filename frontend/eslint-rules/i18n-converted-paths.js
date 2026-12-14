/**
 * The i18n ratchet: files and folders whose user-visible strings are
 * converted to t(). ESLint's filaops/no-literal-string rule is an error in
 * every path listed here, so a new literal string in a converted screen fails
 * `npm run lint`.
 *
 * Add a path when its strings are converted. Do not remove one: coverage only
 * goes up. `npm run lint:i18n-report` lists the literals left everywhere else.
 *
 * Paths are ESLint globs relative to frontend/.
 */
export const I18N_CONVERTED_PATHS = [
  // Translation layer itself
  "src/i18n/**/*.{js,jsx}",
  // App shell: sidebar, top bar, breadcrumbs
  "src/components/AdminLayout.jsx",
  "src/components/Breadcrumbs.jsx",
  "src/components/SecurityBadge.jsx",
  "src/components/nav/**/*.{js,jsx}",
  // Sign-in pages
  "src/pages/admin/AdminLogin.jsx",
  "src/pages/admin/ForgotPassword.jsx",
  "src/pages/admin/ResetPassword.jsx",
  // Settings page and the sections it renders
  "src/pages/admin/AdminSettings.jsx",
  "src/components/LicenseSection.jsx",
  "src/components/settings/QualitySettingsSection.jsx",
  "src/components/settings/SerialNumberSettingsSection.jsx",
  "src/components/settings/LanguageSelect.jsx",
  "src/components/settings/LanguageSettingField.jsx",
  // First-Run Setup language step
  "src/components/onboarding/**/*.{js,jsx}",
];
