/**
 * Fetch wrapper with auth, JSON parsing, retries, and typed errors.
 *
 * Auth: Uses httpOnly cookies (credentials: 'include'). No manual token handling.
 * Usage: const api = createApiClient({ baseUrl: API_URL });
 *
 * Token refresh: on 401, attempts a silent /auth/refresh before giving up.
 * Single-flight guard prevents duplicate refresh requests when multiple calls
 * fail simultaneously.
 */
import { emit } from "./events";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Shared refresh state — module-level so all client instances share it
let _refreshPromise = null;

async function attemptTokenRefresh(baseUrl) {
  if (_refreshPromise) return _refreshPromise;
  _refreshPromise = fetch(`${baseUrl}/api/v1/auth/refresh`, {
    method: "POST",
    credentials: "include",
  })
    .then((res) => res.ok)
    .catch(() => false)
    .finally(() => { _refreshPromise = null; });
  return _refreshPromise;
}

export class ApiError extends Error {
  /** @param {number} status @param {any} payload */
  constructor(message, status, payload) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

/**
 * @typedef {Object} ApiConfig
 * @property {string} baseUrl
 * @property {() => (void|Promise<void>)} [onUnauthorized]
 * @property {(err:ApiError)=>void} [onError]
 * @property {Record<string,string>} [defaultHeaders]
 */
export function createApiClient(/** @type {ApiConfig} */ cfg) {
  const base = cfg.baseUrl.replace(/\/+$/, "");

  /** @param {RequestInit & {json?: any, retry?: number, inlineValidation?: boolean}} init */
  async function doFetch(
    path,
    init = /** @type {RequestInit & {json?:any,retry?:number}} */ ({})
  ) {
    const url = path.startsWith("http")
      ? path
      : `${base}${path.startsWith("/") ? "" : "/"}${path}`;
    const headers = {
      Accept: "application/json",
      ...(init.json !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(cfg.defaultHeaders || {}),
      ...(init.headers || {}),
    };
    const retry = Math.max(0, init.retry ?? 2);
    let attempt = 0;

    while (true) {
      const res = await fetch(url, {
        ...init,
        credentials: "include",
        headers,
        body: init.json !== undefined ? JSON.stringify(init.json) : init.body,
      }).catch((e) => ({
        ok: false,
        status: 0,
        text: async () => String(e?.message || "Network error"),
      }));

      // 401: try a silent token refresh first, then retry the original request.
      // Only attempt refresh once per request (don't refresh if refresh itself 401s).
      if (res.status === 401) {
        if (!init._refreshed) {
          const refreshed = await attemptTokenRefresh(base);
          if (refreshed) {
            // Token renewed — retry the original request exactly once
            return doFetch(path, { ...init, _refreshed: true });
          }
        }
        // Refresh failed (or already retried) — session is genuinely expired
        if (cfg.onUnauthorized) await cfg.onUnauthorized();
        return;
      }

      if (res.ok) {
        // why: 204/205 (e.g. DELETE) have no body; res.json() would throw
        if (res.status === 204 || res.status === 205) return null;
        const ct = res.headers?.get?.("content-type") || "";
        const txt = await res.text();
        if (!txt) return null;
        if (ct.includes("application/json")) return JSON.parse(txt);
        try {
          return JSON.parse(txt);
        } catch {
          return txt;
        }
      }

      const isRetryable = [0, 429, 500, 502, 503, 504].includes(res.status);
      if (isRetryable && attempt < retry) {
        const backoff = Math.min(2000 * (attempt + 1), 6000);
        await sleep(backoff);
        attempt++;
        continue;
      }

      // why: the body can only be read once, so read text and parse it
      let payload = await res.text();
      try {
        payload = JSON.parse(payload);
      } catch { /* keep raw text */ }
      const detail =
        payload && typeof payload === "object" ? payload.detail : undefined;
      const message =
        (typeof detail === "string" ? detail : detail?.message) ||
        (payload && typeof payload === "object" ? payload.message : undefined) ||
        `HTTP ${res.status}`;
      const err = new ApiError(message, res.status, payload);
      // Forms showing validation at the input should not also trigger a toast.
      if (!(init.inlineValidation && (res.status === 400 || res.status === 422))) {
        emit("api:error", {
          url,
          method: init.method || "GET",
          status: res.status,
          message,
          detail,
        });
      }
      try {
        cfg.onError?.(err);
      } catch { /* callback error silently */ }
      throw err;
    }
  }

  return {
    get: (p, init) => doFetch(p, { ...init, method: "GET" }),
    post: (p, json, init) => doFetch(p, { ...init, method: "POST", json }),
    put: (p, json, init) => doFetch(p, { ...init, method: "PUT", json }),
    patch: (p, json, init) => doFetch(p, { ...init, method: "PATCH", json }),
    delete: (p, init) => doFetch(p, { ...init, method: "DELETE" }),
    ApiError,
  };
}

