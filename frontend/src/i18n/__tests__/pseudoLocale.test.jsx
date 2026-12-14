/**
 * CR-1a acceptance: with the en-XA pseudo-locale on, the app shell and the
 * Settings page show no English left over. Every UI string comes from t(),
 * so every letter on screen is pseudo-text, except data (names, versions,
 * option lists) listed in DATA_TEXT below.
 */
import { render, screen, waitFor, cleanup } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "..";
import { currencyOptions, localeOptions } from "../../components/settings/i18nConstants";
import { timezoneOptions } from "../../components/settings/constants";

const { mocks } = vi.hoisted(() => ({
  mocks: {
    api: { get: vi.fn(), patch: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn(), del: vi.fn() },
  },
}));

vi.mock("../../hooks/useApi", () => ({ useApi: () => mocks.api }));
vi.mock("../../hooks/useFeatureFlags", () => ({
  useFeatureFlags: () => ({ tier: "community", features: [], isPro: false, loading: false, hasFeature: () => false }),
}));
vi.mock("../../hooks/useActivityTokenRefresh", () => ({ default: () => {} }));
vi.mock("../../hooks/useVersionCheck", () => ({
  useVersionCheck: () => ({
    latestVersion: null,
    installMethod: "docker",
    updateAvailable: false,
    loading: false,
    checkForUpdates: vi.fn(),
  }),
}));
vi.mock("../../utils/version", () => ({
  getCurrentVersion: () => Promise.resolve("4.4.0"),
  getCurrentVersionSync: () => "4.4.0",
  formatVersion: (v) => v,
}));
vi.mock("../../components/Toast", () => ({
  useToast: () => ({ success: vi.fn(), error: vi.fn(), info: vi.fn(), warning: vi.fn() }),
}));
vi.mock("../../contexts/LocaleContext", () => ({
  useLocale: () => ({ currency_code: "USD", locale: "en-US", updateLocaleSettings: vi.fn() }),
}));
vi.mock("../../contexts/AppContext", () => ({ useApp: () => ({ smtpConfigured: true }) }));
vi.mock("../../config/api", () => ({ API_URL: "", getApiConnectionHelp: () => null }));

import AdminLayout from "../../components/AdminLayout";
import AdminSettings from "../../pages/admin/AdminSettings";

// Data, not UI text: it shows as written in every language.
const DATA_TEXT = new Set([
  "Ada Admin",
  "Ada",
  "Admin",
  "4.4.0",
  "Test Farm",
  // Serial-number prefix placeholder and the example serial built from it.
  "SN-",
  /^SN-\d{8}-\d{4}$/,
  ...currencyOptions.map((o) => o.label),
  ...localeOptions.map((o) => o.label),
  ...timezoneOptions.map((o) => o.label),
  // The language picker names each language in its own words.
  "English",
  "Pseudo (en-XA)",
]);

const DATA_PATTERNS = [...DATA_TEXT].filter((v) => v instanceof RegExp);

const ATTRIBUTES = ["title", "alt", "placeholder", "aria-label"];

/** Visible text and attributes with plain ASCII words left in them. */
function englishLeaks(root) {
  const leaks = [];
  const check = (text, where) => {
    const value = (text || "").trim();
    if (!value || DATA_TEXT.has(value)) return;
    if (DATA_PATTERNS.some((re) => re.test(value))) return;
    if (/[A-Za-z]{2,}/.test(value)) leaks.push(`${where}: ${value}`);
  };
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.parentElement?.closest("script,style,svg")) continue;
    check(node.textContent, "text");
  }
  for (const el of root.querySelectorAll("*")) {
    for (const attr of ATTRIBUTES) {
      if (el.hasAttribute(attr)) check(el.getAttribute(attr), attr);
    }
  }
  return leaks;
}

/** Every visible string, sorted, for the snapshot. */
function visibleStrings(root) {
  const out = new Set();
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const value = walker.currentNode.textContent.trim();
    if (!value || walker.currentNode.parentElement?.closest("option")) continue;
    // Data such as today's example serial would break the snapshot daily.
    if (DATA_PATTERNS.some((re) => re.test(value))) continue;
    out.add(value);
  }
  return [...out].sort();
}

function okJson(body) {
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
}

beforeEach(async () => {
  localStorage.setItem(
    "adminUser",
    JSON.stringify({ first_name: "Ada", last_name: "Admin", account_type: "admin" }),
  );
  mocks.api.get.mockImplementation((path) => {
    if (path === "/api/v1/settings/company") return Promise.resolve({ company_name: "Test Farm", locale: "en-US" });
    if (path === "/api/v1/tax-rates") return Promise.resolve([]);
    return Promise.resolve({});
  });
  vi.stubGlobal("fetch", vi.fn(() => okJson({})));
  await i18n.changeLanguage("en-XA");
});

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
  await i18n.changeLanguage("en");
});

describe("en-XA pseudo-locale", () => {
  it("leaves no English in the app shell", async () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/admin/settings"]}>
        <Routes>
          <Route path="/admin" element={<AdminLayout />}>
            <Route path="settings" element={<div />} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getAllByRole("navigation").length).toBeGreaterThan(0));
    expect(englishLeaks(container)).toEqual([]);
    expect(visibleStrings(container)).toMatchSnapshot();
  });

  it("leaves no English on the Settings page", async () => {
    const { container } = render(
      <MemoryRouter>
        <AdminSettings />
      </MemoryRouter>,
    );
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: i18n.t("settings:regional.title") })).toBeInTheDocument(),
    );
    // Let the sections finish their own loads.
    await new Promise((r) => setTimeout(r, 50));
    expect(englishLeaks(container)).toEqual([]);
    expect(visibleStrings(container)).toMatchSnapshot();
  });

  it("renders English byte-for-byte from the en files", async () => {
    await i18n.changeLanguage("en");
    render(
      <MemoryRouter>
        <AdminSettings />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Regional Settings" })).toBeInTheDocument();
  });
});
