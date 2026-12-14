import React, { useState, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { useTranslation, Trans } from "react-i18next";
import { useApi } from "../../hooks/useApi";
import { API_URL } from "../../config/api";
import { useToast } from "../../components/Toast";
import { useVersionCheck } from "../../hooks/useVersionCheck";
import { getCurrentVersion, getCurrentVersionSync, formatVersion } from "../../utils/version";
import { formatPhoneNumber, timezoneOptions } from "../../components/settings/constants";
import { currencyOptions, localeOptions } from "../../components/settings/i18nConstants";
import { useLocale } from "../../contexts/LocaleContext";
import LicenseSection from "../../components/LicenseSection";
import LanguageSettingField from "../../components/settings/LanguageSettingField";
import QualitySettingsSection from "../../components/settings/QualitySettingsSection";
import SerialNumberSettingsSection from "../../components/settings/SerialNumberSettingsSection";
import { useApp } from "../../contexts/AppContext";

const AdminSettings = () => {
  const { t } = useTranslation("settings");
  const api = useApi();
  const toast = useToast();
  const { smtpConfigured } = useApp();
  const { updateLocaleSettings } = useLocale();
  const [taxRates, setTaxRates] = useState([]);
  const [newTaxRate, setNewTaxRate] = useState({ name: "", rate_percent: "", is_default: false });
  const [savingTaxRate, setSavingTaxRate] = useState(false);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploadingLogo, setUploadingLogo] = useState(false);
  const fileInputRef = useRef(null);
  const {
    latestVersion,
    installMethod,
    updateAvailable,
    loading: checkingUpdate,
    checkForUpdates,
  } = useVersionCheck();
  // The Tauri auto-updater is the source of truth for desktop installs, so
  // the SPA's manual "Check for Updates → GitHub poll → docker-compose
  // runbook" flow doesn't apply. Hide that UI and show a short explainer
  // pointing users at the tray icon instead.
  const isTauriInstall = installMethod === "tauri";
  const [checkingManually, setCheckingManually] = useState(false);
  const [currentVersion, setCurrentVersion] = useState(getCurrentVersionSync());

  // Form state
  const [form, setForm] = useState({
    company_name: "",
    company_address_line1: "",
    company_address_line2: "",
    company_city: "",
    company_state: "",
    company_zip: "",
    company_country: "USA",
    timezone: "America/New_York",
    currency_code: "USD",
    locale: "en-US",
    company_phone: "",
    company_email: "",
    company_website: "",
    tax_enabled: false,
    tax_rate_percent: "",
    tax_name: "Sales Tax",
    tax_registration_number: "",
    default_quote_validity_days: 30,
    quote_terms: "",
    quote_footer: "",
    business_hours_start: 8,
    business_hours_end: 16,
    business_days_per_week: 5,
    business_work_days: "0,1,2,3,4", // Mon-Fri
    default_margin_percent: "",
    auto_dispatch: false,
  });

  useEffect(() => {
    fetchSettings();
    fetchCurrentVersion();
    fetchTaxRates();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fetchCurrentVersion = async () => {
    try {
      const version = await getCurrentVersion();
      setCurrentVersion(version);
    } catch (error) {
      console.error('Failed to fetch current version:', error);
      // Keep the sync fallback version
    }
  };

  const fetchSettings = async () => {
    try {
      const data = await api.get(`/api/v1/settings/company`);
      setSettings(data);
      setForm({
        company_name: data.company_name || "",
        company_address_line1: data.company_address_line1 || "",
        company_address_line2: data.company_address_line2 || "",
        company_city: data.company_city || "",
        company_state: data.company_state || "",
        company_zip: data.company_zip || "",
        company_country: data.company_country || "USA",
        timezone: data.timezone || "America/New_York",
        currency_code: data.currency_code || "USD",
        locale: data.locale || "en-US",
        company_phone: data.company_phone || "",
        company_email: data.company_email || "",
        company_website: data.company_website || "",
        tax_enabled: data.tax_enabled || false,
        tax_rate_percent: data.tax_rate_percent || "",
        tax_name: data.tax_name || "Sales Tax",
        tax_registration_number: data.tax_registration_number || "",
        default_quote_validity_days: data.default_quote_validity_days || 30,
        quote_terms: data.quote_terms || "",
        quote_footer: data.quote_footer || "",
        business_hours_start: data.business_hours_start ?? 8,
        business_hours_end: data.business_hours_end ?? 16,
        business_days_per_week: data.business_days_per_week ?? 5,
        business_work_days: data.business_work_days || "0,1,2,3,4",
        default_margin_percent: data.default_margin_percent ?? "",
        auto_dispatch: Boolean(data.auto_dispatch),
      });
    } catch (error) {
      toast.error(t("page.loadFailed", { message: error.message }));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: type === "checkbox" ? checked : value,
    }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);

    try {
      const data = await api.patch(`/api/v1/settings/company`, {
        ...form,
        tax_rate_percent: form.tax_rate_percent
          ? parseFloat(form.tax_rate_percent)
          : null,
        default_quote_validity_days: parseInt(
          form.default_quote_validity_days
        ),
        default_margin_percent: form.default_margin_percent
          ? parseFloat(form.default_margin_percent)
          : null,
      });
      setSettings(data);
      // Push locale changes so all components reflect immediately without reload
      updateLocaleSettings({ currency_code: data.currency_code, locale: data.locale });
      toast.success(t("page.saved"));
    } catch (error) {
      toast.error(t("page.saveFailed", { message: error.message }));
    } finally {
      setSaving(false);
    }
  };

  // --------------- Tax Rate CRUD ---------------

  const fetchTaxRates = async () => {
    try {
      const data = await api.get("/api/v1/tax-rates");
      setTaxRates(data);
    } catch { /* non-critical */ }
  };

  const handleAddTaxRate = async (e) => {
    e.preventDefault();
    if (!newTaxRate.name || !newTaxRate.rate_percent) return;
    setSavingTaxRate(true);
    try {
      await api.post("/api/v1/tax-rates", {
        name: newTaxRate.name,
        rate_percent: parseFloat(newTaxRate.rate_percent),
        is_default: newTaxRate.is_default,
      });
      setNewTaxRate({ name: "", rate_percent: "", is_default: false });
      await fetchTaxRates();
      toast.success(t("taxRates.added"));
    } catch (err) {
      toast.error(t("taxRates.addFailed", { message: err.message }));
    } finally {
      setSavingTaxRate(false);
    }
  };

  const handleSetDefault = async (id) => {
    try {
      await api.patch(`/api/v1/tax-rates/${id}`, { is_default: true });
      await fetchTaxRates();
    } catch (err) {
      toast.error(t("taxRates.updateFailed", { message: err.message }));
    }
  };

  const handleDeleteTaxRate = async (id) => {
    try {
      await api.delete(`/api/v1/tax-rates/${id}`);
      await fetchTaxRates();
      toast.success(t("taxRates.deactivated"));
    } catch (err) {
      toast.error(t("taxRates.deactivateFailed", { message: err.message }));
    }
  };

  // --------------- Logo ---------------

  const handleLogoUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setUploadingLogo(true);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(`${API_URL}/api/v1/settings/company/logo`, {
        method: "POST",
        credentials: "include",
        body: formData,
      });

      if (response.ok) {
        toast.success(t("logo.uploaded"));
        fetchSettings();
      } else {
        const errData = await response.json();
        toast.error(errData.detail || t("logo.uploadFailedGeneric"));
      }
    } catch (error) {
      toast.error(t("logo.uploadFailed", { message: error.message }));
    } finally {
      setUploadingLogo(false);
    }
  };

  const handleLogoDelete = async () => {
    if (!confirm(t("logo.confirmDelete"))) return;

    try {
      await api.del(`/api/v1/settings/company/logo`);
      toast.success(t("logo.deleted"));
      fetchSettings();
    } catch (error) {
      toast.error(t("logo.deleteFailed", { message: error.message }));
    }
  };

  if (loading) {
    return <div className="p-6 text-white">{t("page.loading")}</div>;
  }

  return (
    <div className="p-6 space-y-6 max-w-4xl">
      <div>
        <h1 className="text-3xl font-bold text-white mb-2">{t("page.title")}</h1>
        <p className="text-gray-400">
          {t("page.subtitle")}
        </p>
      </div>

      {smtpConfigured === false && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 flex items-start gap-3">
          <svg className="w-5 h-5 text-amber-400 mt-0.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
          </svg>
          <div>
            <h3 className="text-sm font-medium text-amber-400">{t("smtp.title")}</h3>
            <p className="text-sm text-amber-400/80 mt-1">
              {t("smtp.body")}
            </p>
          </div>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        {/* Company Logo */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            {t("logo.title")}
          </h2>
          <div className="flex items-center gap-6">
            {settings?.has_logo ? (
              <div className="relative">
                <img
                  src={`${API_URL}/api/v1/settings/company/logo?revision=${encodeURIComponent(settings.updated_at)}`}
                  alt={t("logo.alt")}
                  className="w-32 h-32 object-contain bg-gray-700 rounded-lg"
                />
                <button
                  type="button"
                  onClick={handleLogoDelete}
                  className="absolute -top-2 -right-2 bg-red-600 hover:bg-red-700 text-white rounded-full w-6 h-6 flex items-center justify-center text-sm"
                >
                  ×
                </button>
              </div>
            ) : (
              <div className="w-32 h-32 bg-gray-700 rounded-lg flex items-center justify-center text-gray-500">
                {t("logo.none")}
              </div>
            )}
            <div>
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleLogoUpload}
                accept="image/png,image/jpeg,image/gif,image/webp"
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={uploadingLogo}
                className="bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white px-4 py-2 rounded-lg transition-colors"
              >
                {uploadingLogo
                  ? t("logo.uploading")
                  : settings?.has_logo
                  ? t("logo.change")
                  : t("logo.upload")}
              </button>
              <p className="text-sm text-gray-400 mt-2">
                {t("logo.formats")}
              </p>
            </div>
          </div>
        </div>

        {/* Company Information */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            {t("company.title")}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.name")}
              </label>
              <input
                type="text"
                name="company_name"
                value={form.company_name}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.companyNamePlaceholder")}
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.addressLine1")}
              </label>
              <input
                type="text"
                name="company_address_line1"
                value={form.company_address_line1}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.addressLine1Placeholder")}
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.addressLine2")}
              </label>
              <input
                type="text"
                name="company_address_line2"
                value={form.company_address_line2}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.addressLine2Placeholder")}
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.city")}
              </label>
              <input
                type="text"
                name="company_city"
                value={form.company_city}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.state")}
              </label>
              <input
                type="text"
                name="company_state"
                value={form.company_state}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.statePlaceholder")}
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.zip")}
              </label>
              <input
                type="text"
                name="company_zip"
                value={form.company_zip}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.country")}
              </label>
              <input
                type="text"
                name="company_country"
                value={form.company_country}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.timezone")}
              </label>
              <select
                name="timezone"
                value={form.timezone}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              >
                {timezoneOptions.map((tz) => (
                  <option key={tz.value} value={tz.value}>
                    {tz.label}
                  </option>
                ))}
              </select>
              <p className="text-sm text-gray-400 mt-1">
                {t("company.timezoneHelp")}
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.phone")}
              </label>
              <input
                type="tel"
                name="company_phone"
                value={form.company_phone}
                onChange={(e) =>
                  setForm((prev) => ({
                    ...prev,
                    company_phone: formatPhoneNumber(e.target.value),
                  }))
                }
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.phonePlaceholder")}
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.email")}
              </label>
              <input
                type="email"
                name="company_email"
                value={form.company_email}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.emailPlaceholder")}
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("company.website")}
              </label>
              <input
                type="url"
                name="company_website"
                value={form.company_website}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("company.websitePlaceholder")}
              />
            </div>
          </div>
        </div>

        {/* Regional Settings */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-1">
            {t("regional.title")}
          </h2>
          <p className="text-sm text-gray-400 mb-4">
            {t("regional.intro")}
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("regional.currency")}
              </label>
              <select
                name="currency_code"
                value={form.currency_code}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              >
                {currencyOptions.map((c) => (
                  <option key={c.value} value={c.value}>{c.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("regional.numberDateFormat")}
              </label>
              <select
                name="locale"
                value={form.locale}
                onChange={handleChange}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              >
                {localeOptions.map((l) => (
                  <option key={l.value} value={l.value}>{l.label}</option>
                ))}
              </select>
              <p className="text-xs text-gray-500 mt-1">
                {t("regional.numberDateHelp")}
              </p>
            </div>
            <LanguageSettingField
              locale={form.locale}
              onLocaleChange={(locale) => setForm((prev) => ({ ...prev, locale }))}
            />
          </div>
        </div>

        {/* Tax Settings */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            {t("tax.title")}
          </h2>
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <input
                type="checkbox"
                id="tax_enabled"
                name="tax_enabled"
                checked={form.tax_enabled}
                onChange={handleChange}
                className="w-5 h-5 rounded bg-gray-700 border-gray-600 text-blue-600 focus:ring-blue-500"
              />
              <label htmlFor="tax_enabled" className="text-white">
                {t("tax.enable")}
              </label>
            </div>

            {form.tax_enabled && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pl-8">
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1">
                    {t("tax.rate")}
                  </label>
                  <input
                    type="number"
                    name="tax_rate_percent"
                    value={form.tax_rate_percent}
                    onChange={handleChange}
                    step="0.01"
                    min="0"
                    max="100"
                    className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                    placeholder="8.25"
                  />
                  <p className="text-sm text-gray-400 mt-1">
                    {t("tax.rateHelp")}
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1">
                    {t("tax.name")}
                  </label>
                  <input
                    type="text"
                    name="tax_name"
                    value={form.tax_name}
                    onChange={handleChange}
                    className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                    placeholder={t("tax.namePlaceholder")}
                  />
                </div>

                <div className="md:col-span-2">
                  <label className="block text-sm font-medium text-gray-300 mb-1">
                    {t("tax.registration")}
                  </label>
                  <input
                    type="text"
                    name="tax_registration_number"
                    value={form.tax_registration_number}
                    onChange={handleChange}
                    className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                    placeholder={t("tax.registrationPlaceholder")}
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Tax Rate Management */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-1">{t("taxRates.title")}</h2>
          <p className="text-sm text-gray-400 mb-4">
            {t("taxRates.intro")}
          </p>

          {/* Existing rates */}
          {taxRates.length > 0 && (
            <div className="mb-4 space-y-2">
              {taxRates.map((tr) => (
                <div key={tr.id} className="flex items-center justify-between bg-gray-700 rounded-lg px-4 py-2">
                  <div className="flex items-center gap-3">
                    <span className="text-white font-medium">{tr.name}</span>
                    <span className="text-gray-300 text-sm">{t("taxRates.ratePercent", { rate: tr.rate_percent.toFixed(2) })}</span>
                    {tr.is_default && (
                      <span className="text-xs bg-blue-600 text-white px-2 py-0.5 rounded-full">{t("taxRates.default")}</span>
                    )}
                  </div>
                  <div className="flex gap-2">
                    {!tr.is_default && (
                      <button
                        type="button"
                        onClick={() => handleSetDefault(tr.id)}
                        className="text-xs text-blue-400 hover:text-blue-300"
                      >
                        {t("taxRates.setDefault")}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleDeleteTaxRate(tr.id)}
                      className="text-xs text-red-400 hover:text-red-300"
                    >
                      {t("taxRates.remove")}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Add rate form */}
          <form onSubmit={handleAddTaxRate} className="flex flex-wrap gap-3 items-end">
            <div>
              <label className="block text-xs text-gray-400 mb-1">{t("taxRates.name")}</label>
              <input
                type="text"
                value={newTaxRate.name}
                onChange={(e) => setNewTaxRate((r) => ({ ...r, name: e.target.value }))}
                placeholder={t("taxRates.namePlaceholder")}
                className="bg-gray-700 border border-gray-600 rounded-lg px-3 py-2 text-white text-sm w-36"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">{t("taxRates.rateLabel")}</label>
              <input
                type="number"
                step="0.001"
                min="0"
                max="100"
                value={newTaxRate.rate_percent}
                onChange={(e) => setNewTaxRate((r) => ({ ...r, rate_percent: e.target.value }))}
                placeholder="5.0"
                className="bg-gray-700 border border-gray-600 rounded-lg px-3 py-2 text-white text-sm w-24"
              />
            </div>
            <div className="flex items-center gap-2 pb-2">
              <input
                type="checkbox"
                id="new_tr_default"
                checked={newTaxRate.is_default}
                onChange={(e) => setNewTaxRate((r) => ({ ...r, is_default: e.target.checked }))}
                className="w-4 h-4"
              />
              <label htmlFor="new_tr_default" className="text-sm text-gray-300">{t("taxRates.default")}</label>
            </div>
            <button
              type="submit"
              disabled={savingTaxRate}
              className="bg-blue-600 hover:bg-blue-700 text-white text-sm px-4 py-2 rounded-lg disabled:opacity-50"
            >
              {savingTaxRate ? t("taxRates.adding") : t("taxRates.add")}
            </button>
          </form>
        </div>

        {/* Quote Settings */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            {t("quote.title")}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("quote.validity")}
              </label>
              <input
                type="number"
                name="default_quote_validity_days"
                value={form.default_quote_validity_days}
                onChange={handleChange}
                min="1"
                max="365"
                className="w-full md:w-48 bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("quote.terms")}
              </label>
              <textarea
                name="quote_terms"
                value={form.quote_terms}
                onChange={handleChange}
                rows={4}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("quote.termsPlaceholder")}
              />
              <p className="text-sm text-gray-400 mt-1">
                {t("quote.termsHelp")}
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("quote.footer")}
              </label>
              <textarea
                name="quote_footer"
                value={form.quote_footer}
                onChange={handleChange}
                rows={2}
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder={t("quote.footerPlaceholder")}
              />
            </div>
          </div>
        </div>

        {/* Pricing Settings */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-1">{t("pricing.title")}</h2>
          <p className="text-sm text-gray-400 mb-4">
            {t("pricing.intro")}
          </p>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              {t("pricing.margin")}
            </label>
            <input
              type="number"
              name="default_margin_percent"
              value={form.default_margin_percent}
              onChange={handleChange}
              min="0"
              max="99.99"
              step="0.01"
              className="w-full md:w-48 bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              placeholder="71.43"
            />
            <p className="text-sm text-gray-500 mt-1">
              {t("pricing.marginHelp")}
            </p>
          </div>
        </div>

        {/* Business Hours Settings */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            {t("hours.title")}
          </h2>
          <p className="text-sm text-gray-400 mb-4">
            {t("hours.intro")}
          </p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("hours.start")}
              </label>
              <input
                type="number"
                name="business_hours_start"
                value={form.business_hours_start}
                onChange={handleChange}
                min="0"
                max="23"
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder="8"
              />
              <p className="text-sm text-gray-400 mt-1">
                {t("hours.startHelp")}
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("hours.end")}
              </label>
              <input
                type="number"
                name="business_hours_end"
                value={form.business_hours_end}
                onChange={handleChange}
                min="0"
                max="23"
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder="16"
              />
              <p className="text-sm text-gray-400 mt-1">
                {t("hours.endHelp")}
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {t("hours.daysPerWeek")}
              </label>
              <input
                type="number"
                name="business_days_per_week"
                value={form.business_days_per_week}
                onChange={handleChange}
                min="1"
                max="7"
                className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
                placeholder="5"
              />
              <p className="text-sm text-gray-400 mt-1">
                {t("hours.daysPerWeekHelp")}
              </p>
            </div>
          </div>
          <div className="mt-4">
            <label className="block text-sm font-medium text-gray-300 mb-1">
              {t("hours.workDays")}
            </label>
            <input
              type="text"
              name="business_work_days"
              value={form.business_work_days}
              onChange={handleChange}
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 text-white"
              placeholder="0,1,2,3,4"
            />
            <p className="text-sm text-gray-400 mt-1">
              {t("hours.workDaysHelp")}
            </p>
          </div>
        </div>

        {/* Dispatch Settings — SCHED-3 */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-1">{t("dispatch.title")}</h2>
          <p className="text-sm text-gray-400 mb-4">
            {t("dispatch.intro")}
          </p>
          <div className="flex items-start gap-4">
            <label className="relative inline-flex items-center cursor-pointer mt-0.5">
              <input
                type="checkbox"
                name="auto_dispatch"
                checked={form.auto_dispatch}
                onChange={handleChange}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-gray-600 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
            </label>
            <div>
              <div className="text-sm font-medium text-white">
                {t("dispatch.autoTitle")}
              </div>
              <p className="text-sm text-gray-400 mt-0.5">
                <Trans
                  t={t}
                  i18nKey="dispatch.autoHelp"
                  components={[<span key="never" className="text-amber-400 font-medium" />]}
                />
              </p>
              {form.auto_dispatch && (
                <p className="text-xs text-blue-400/80 mt-1.5 bg-blue-500/10 border border-blue-500/20 rounded px-2 py-1">
                  {t("dispatch.autoOn")}
                </p>
              )}
            </div>
          </div>
        </div>

        {/* Quality (QC) dial — #784 QMS */}
        <QualitySettingsSection />

        {/* Serial-number prefix (shop-wide) */}
        <SerialNumberSettingsSection />

        {/* AI Configuration moved to /admin/integrations in PR-05.
            Operators with bookmarks/muscle memory pointing here would
            otherwise think the section disappeared — leave a small
            sign-post pointing to the new home. */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-2">
            {t("aiConfig.title")}
          </h2>
          <p className="text-sm text-gray-400">
            <Trans
              t={t}
              i18nKey="aiConfig.body"
              components={[
                <Link
                  key="integrations"
                  to="/admin/integrations"
                  className="text-blue-400 hover:text-blue-300 underline"
                />,
              ]}
            />
          </p>
        </div>

        {/* License & Subscription */}
        <LicenseSection />

        {/* Version & Updates */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            {t("updates.title")}
          </h2>
          <div className="space-y-4">
            <div>
              <p className="text-sm text-gray-400 mb-2">{t("updates.current")}</p>
              <p className="text-lg font-semibold text-white">
                {t("updates.version", { version: formatVersion(currentVersion) })}
              </p>
            </div>

            {isTauriInstall ? (
              // Tauri install: the auto-updater handles version detection +
              // download + swap, so we don't fetch GitHub from the SPA. Show
              // a short explainer pointing users at the tray icon so they
              // know where the "check now" affordance lives, and surface the
              // install method so a customer support screenshot includes
              // enough context to identify the deployment shape.
              <div>
                <p className="text-sm text-gray-400 mb-2">{t("updates.channel")}</p>
                <p className="text-sm text-gray-300">
                  <Trans
                    t={t}
                    i18nKey="updates.desktopHelp"
                    components={[<strong key="check" />]}
                  />
                </p>
              </div>
            ) : (
              <>
                {latestVersion && (
                  <div>
                    <p className="text-sm text-gray-400 mb-2">{t("updates.latestVersion")}</p>
                    <div className="flex items-center gap-3">
                      <p className="text-lg font-semibold text-white">
                        {t("updates.version", { version: formatVersion(latestVersion) })}
                      </p>
                      {updateAvailable ? (
                        <span className="px-2 py-1 bg-blue-600 text-blue-100 text-xs rounded-md">
                          {t("updates.updateAvailable")}
                        </span>
                      ) : (
                        <span className="px-2 py-1 bg-green-600 text-green-100 text-xs rounded-md">
                          {t("updates.upToDate")}
                        </span>
                      )}
                    </div>
                  </div>
                )}

                <div className="flex items-center gap-3 pt-2">
                  <button
                    type="button"
                    onClick={async () => {
                      setCheckingManually(true);
                      await checkForUpdates(true);
                      setCheckingManually(false);
                      if (updateAvailable) {
                        toast.success(
                          t("updates.available", { version: formatVersion(latestVersion) })
                        );
                      } else {
                        toast.success(t("updates.runningLatest"));
                      }
                    }}
                    disabled={checkingUpdate || checkingManually}
                    className="bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white px-4 py-2 rounded-lg transition-colors text-sm"
                  >
                    {checkingUpdate || checkingManually
                      ? t("updates.checking")
                      : t("updates.check")}
                  </button>
                  {latestVersion && updateAvailable && (
                    <a
                      href={`https://github.com/BLB3DPrinting/filaops/releases/tag/v${formatVersion(
                        latestVersion
                      )}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-400 hover:text-blue-300 text-sm underline"
                    >
                      {t("updates.releaseNotes")}
                    </a>
                  )}
                </div>
              </>
            )}
          </div>
        </div>

        {/* Save Button */}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white font-semibold px-6 py-3 rounded-lg transition-colors"
          >
            {saving ? t("page.saving") : t("page.save")}
          </button>
        </div>
      </form>
    </div>
  );
};

export default AdminSettings;
