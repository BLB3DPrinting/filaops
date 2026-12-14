import nav from "../i18n/locales/en/nav.json";

/**
 * Paths that appear in breadcrumb trails but don't map to real pages.
 * These are rendered as plain text instead of links to avoid 404s.
 */
export const NON_NAVIGABLE_PATHS = new Set([
  "/admin/inventory",
  "/admin/materials",
]);

/**
 * Route path → English label map. The labels live in the "nav" translation
 * namespace under `breadcrumbs`, keyed by path, so Breadcrumbs.jsx renders
 * them in the current language; this English copy keeps buildBreadcrumbs
 * pure and testable.
 * Intermediate paths (e.g. /admin/inventory) that aren't real pages
 * are included so the breadcrumb trail remains complete.
 */
export const ROUTE_LABELS = nav.breadcrumbs;

/**
 * Checks if a path segment looks like a dynamic ID (numeric or UUID-like).
 */
export function isDynamicSegment(segment) {
  return /^\d+$/.test(segment) || /^[0-9a-f-]{36}$/i.test(segment);
}

/**
 * Build breadcrumb items from the current URL pathname.
 * Returns an array of { label, path, isLast }.
 */
export function buildBreadcrumbs(pathname) {
  // Strip trailing slash
  const cleanPath = pathname.replace(/\/$/, "") || "/admin";

  // Don't show breadcrumbs on dashboard
  if (cleanPath === "/admin") return [];

  const segments = cleanPath.split("/").filter(Boolean); // ['admin', 'orders', '123']
  const crumbs = [];

  // Always start with Dashboard
  crumbs.push({ label: "Dashboard", path: "/admin" });

  // Build cumulative paths from segments (skip 'admin' since it's the root)
  for (let i = 1; i < segments.length; i++) {
    const cumulativePath = "/" + segments.slice(0, i + 1).join("/");
    const segment = segments[i];

    if (isDynamicSegment(segment)) {
      crumbs.push({ label: `#${segment}`, path: cumulativePath });
    } else {
      const label =
        ROUTE_LABELS[cumulativePath] ||
        segment
          .split("-")
          .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
          .join(" ");
      crumbs.push({ label, path: cumulativePath });
    }
  }

  // Mark the last item
  if (crumbs.length > 0) {
    crumbs[crumbs.length - 1].isLast = true;
  }

  return crumbs;
}
