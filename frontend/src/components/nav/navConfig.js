/**
 * Admin sidebar structure: groups, destinations, and their access gates.
 *
 * Extracted verbatim from AdminLayout.jsx. Entries carry adminOnly / proOnly /
 * feature flags; AdminLayout filters on them at render time.
 *
 * `labelKey` is a key in the "nav" translation namespace
 * (i18n/locales/<lang>/nav.json), not display text.
 */

import {
  BOMIcon,
  OrdersIcon,
  QuotesIcon,
  PaymentsIcon,
  MessagesIcon,
  ProductionIcon,
  ShippingIcon,
  ItemsIcon,
  PurchasingIcon,
  WorkCentersIcon,
  PrintersIcon,
  CustomersIcon,
  MaterialImportIcon,
  InventoryIcon,
  AnalyticsIcon,
  AccountingIcon,
  IntegrationsIcon,
  SettingsIcon,
  QualityIcon,
  InvoicesIcon,
  CommandCenterIcon,
} from "./navIcons";

const navGroups = [
  {
    labelKey: null, // No header — home screen entry
    items: [
      {
        path: "/admin",
        labelKey: "items.commandCenter",
        icon: CommandCenterIcon,
        end: true,
      },
      {
        path: "/admin/dashboard",
        labelKey: "items.analytics",
        icon: AnalyticsIcon,
      },
      {
        // Advanced Analytics (revenue/customer/product/profit dashboard) is a
        // wholly-PRO page behind reports_advanced. It had a route + page but no
        // nav entry — reachable only by typing the URL. Surface it badged so
        // non-PRO sees the upgrade prompt instead of a hidden dead-end.
        path: "/admin/analytics",
        labelKey: "items.advancedAnalytics",
        icon: AnalyticsIcon,
        adminOnly: true,
        proOnly: true,
        feature: "reports_advanced",
      },
    ],
  },
  {
    labelKey: "groups.sales",
    items: [
      {
        path: "/admin/customers",
        labelKey: "items.customers",
        icon: CustomersIcon,
        adminOnly: true,
      },
      { path: "/admin/quotes", labelKey: "items.quotes", icon: QuotesIcon },
      { path: "/admin/orders", labelKey: "items.orders", icon: OrdersIcon },
      { path: "/admin/shipping", labelKey: "items.shipping", icon: ShippingIcon },
      { path: "/admin/messages", labelKey: "items.messages", icon: MessagesIcon },
    ],
  },
  {
    labelKey: "groups.money",
    adminOnly: true,
    items: [
      {
        path: "/admin/invoices",
        labelKey: "items.invoices",
        icon: InvoicesIcon,
        adminOnly: true,
      },
      {
        path: "/admin/payments",
        labelKey: "items.payments",
        icon: PaymentsIcon,
        adminOnly: true,
      },
      {
        path: "/admin/accounting",
        labelKey: "items.accounting",
        icon: AccountingIcon,
        adminOnly: true,
      },
    ],
  },
  {
    labelKey: "groups.operations",
    items: [
      { path: "/admin/production", labelKey: "items.production", icon: ProductionIcon },
      {
        path: "/admin/manufacturing",
        labelKey: "items.workCentersRoutings",
        icon: WorkCentersIcon,
      },
      { path: "/admin/printers", labelKey: "items.printers", icon: PrintersIcon },
      {
        path: "/admin/bambuddy",
        labelKey: "items.bambuddy",
        icon: PrintersIcon,
        adminOnly: true,
        proOnly: true,
        feature: "bambu_integration",
      },
      {
        path: "/admin/spools",
        labelKey: "items.materialSpools",
        icon: InventoryIcon,
        adminOnly: true,
      },
      {
        path: "/admin/intake-studio",
        labelKey: "items.intakeStudio",
        icon: ProductionIcon,
        adminOnly: true,
        // Intake Studio gates access on isPro at the page level (the
        // intake_unified_flow flag only switches the UI variant, it is not
        // the access gate), so this is proOnly with no feature filter —
        // available to every PRO tier. This is the original PRO-leak audit
        // finding (2026-07-01): the item was previously adminOnly-only.
        proOnly: true,
      },
      {
        path: "/admin/intake-batch",
        labelKey: "items.intakeBatch",
        icon: ProductionIcon,
        adminOnly: true,
        // Same access model as Intake Studio — isPro page gate, no feature.
        proOnly: true,
      },
      {
        path: "/admin/print-batches",
        labelKey: "items.printBatches",
        icon: PrintersIcon,
        adminOnly: true,
        // One plate carrying several orders' print steps (PRO print batches).
        // Same access model as Intake Studio: an isPro gate on the page.
        proOnly: true,
      },
    ],
  },
  {
    labelKey: "groups.inventory",
    items: [
      { path: "/admin/items", labelKey: "items.items", icon: ItemsIcon },
      { path: "/admin/bom", labelKey: "items.billOfMaterials", icon: BOMIcon },
      {
        path: "/admin/locations",
        labelKey: "items.locations",
        icon: InventoryIcon,
        adminOnly: true,
      },
      {
        path: "/admin/inventory/transactions",
        labelKey: "items.transactions",
        icon: InventoryIcon,
        adminOnly: true,
      },
      {
        path: "/admin/inventory/cycle-count",
        labelKey: "items.cycleCount",
        icon: InventoryIcon,
        adminOnly: true,
      },
    ],
  },
  {
    labelKey: "groups.purchasing",
    items: [
      { path: "/admin/purchasing", labelKey: "items.purchasing", icon: PurchasingIcon },
      {
        path: "/admin/materials/import",
        labelKey: "items.importMaterials",
        icon: MaterialImportIcon,
        adminOnly: true,
      },
    ],
  },
  {
    labelKey: "groups.b2bPortal",
    adminOnly: true,
    proOnly: true,
    items: [
      {
        path: "/admin/access-requests",
        labelKey: "items.accessRequests",
        icon: CustomersIcon,
        adminOnly: true,
      },
      {
        path: "/admin/catalogs",
        labelKey: "items.catalogs",
        icon: ItemsIcon,
        adminOnly: true,
      },
      {
        path: "/admin/price-levels",
        labelKey: "items.priceLevels",
        icon: AccountingIcon,
        adminOnly: true,
        proOnly: true,
      },
    ],
  },
  {
    labelKey: "groups.quality",
    items: [
      {
        path: "/admin/quality",
        labelKey: "items.qualityDashboard",
        icon: QualityIcon,
      },
      {
        path: "/admin/quality/plans",
        labelKey: "items.qualityPlans",
        icon: QualityIcon,
      },
      {
        path: "/admin/quality/traceability",
        labelKey: "items.materialTraceability",
        icon: QualityIcon,
      },
    ],
  },
  {
    labelKey: "groups.admin",
    adminOnly: true,
    items: [
      {
        path: "/admin/users",
        labelKey: "items.teamMembers",
        icon: CustomersIcon,
        adminOnly: true,
      },
      {
        path: "/admin/security",
        labelKey: "items.securityAudit",
        icon: QualityIcon,
        adminOnly: true,
      },
      {
        path: "/admin/settings",
        labelKey: "items.settings",
        icon: SettingsIcon,
        adminOnly: true,
      },
      {
        path: "/admin/integrations",
        labelKey: "items.integrations",
        icon: IntegrationsIcon,
        adminOnly: true,
      },
      {
        path: "/admin/license",
        labelKey: "items.license",
        icon: SettingsIcon,
        adminOnly: true,
      },
      {
        path: "/admin/orders/import",
        labelKey: "items.importOrders",
        icon: MaterialImportIcon,
        adminOnly: true,
      },
      {
        path: "/admin/scrap-reasons",
        labelKey: "items.scrapReasons",
        icon: SettingsIcon,
        adminOnly: true,
      },
      {
        path: "/admin/material-types",
        labelKey: "items.materialTypes",
        icon: SettingsIcon,
        adminOnly: true,
      },
    ],
  },
];

export { navGroups };
