import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import type { Session } from "@/types";

/**
 * Sessions are kept per scope so a shopper logged in to one store, a store owner and the platform admin never
 * share tokens:  "platform" (admin + store dashboards)  |  "store:<slug>" (customer of that storefront).
 */
export type Scope = string;
const KEY = (scope: Scope) => `session:${scope}`;

export function scopeFromPath(pathname: string): Scope {
  const m = /^\/store\/([^/]+)/.exec(pathname);
  return m ? `store:${m[1].toLowerCase()}` : "platform";
}

export function readSession(scope: Scope): Session | null {
  try {
    const raw = localStorage.getItem(KEY(scope));
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export function writeSession(scope: Scope, session: Session | null) {
  try {
    if (session) localStorage.setItem(KEY(scope), JSON.stringify(session));
    else localStorage.removeItem(KEY(scope));
  } catch {
    /* storage unavailable */
  }
  window.dispatchEvent(new CustomEvent("auth:changed", { detail: scope }));
}

type Cfg = InternalAxiosRequestConfig & { _scope?: Scope; _retried?: boolean };

const API_BASE: string = (import.meta.env.VITE_API_URL as string | undefined) || "/api/v1";
export const api = axios.create({ baseURL: API_BASE, timeout: 20000 });

api.interceptors.request.use((config: Cfg) => {
  const scope = config._scope ?? scopeFromPath(window.location.pathname);
  config._scope = scope;
  if (scope.startsWith("store:")) config.headers.set("X-Tenant-Slug", scope.slice(6));
  const session = readSession(scope);
  if (session && !config.headers.has("Authorization")) config.headers.set("Authorization", `Bearer ${session.access_token}`);
  return config;
});

const refreshing = new Map<Scope, Promise<Session | null>>();

async function refreshSession(scope: Scope): Promise<Session | null> {
  const current = readSession(scope);
  if (!current) return null;
  if (!refreshing.has(scope)) {
    const headers: Record<string, string> = scope.startsWith("store:") ? { "X-Tenant-Slug": scope.slice(6) } : {};
    const p = axios
      .post(`${API_BASE}/auth/refresh`, { refresh_token: current.refresh_token }, { headers })
      .then((r) => { writeSession(scope, r.data as Session); return r.data as Session; })
      .catch(() => { writeSession(scope, null); return null; })
      .finally(() => refreshing.delete(scope));
    refreshing.set(scope, p);
  }
  return refreshing.get(scope)!;
}

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const config = error.config as Cfg | undefined;
    const url = config?.url ?? "";
    if (error.response?.status === 401 && config && !config._retried && !url.includes("/auth/login") && !url.includes("/auth/refresh")) {
      config._retried = true;
      const scope = config._scope ?? scopeFromPath(window.location.pathname);
      const fresh = await refreshSession(scope);
      if (fresh) {
        config.headers.set("Authorization", `Bearer ${fresh.access_token}`);
        return api.request(config);
      }
    }
    return Promise.reject(error);
  },
);

interface ApiErrorBody { error?: { code?: string; message?: string; details?: unknown } }

export function getErrorMessage(err: unknown, fallback = "Something went wrong"): string {
  if (axios.isAxiosError(err)) {
    const body = err.response?.data as ApiErrorBody | undefined;
    const details = body?.error?.details;
    if (Array.isArray(details) && details.length && typeof details[0] === "object") {
      const d = details[0] as { field?: string; message?: string };
      return d.field ? `${d.field}: ${d.message}` : d.message ?? fallback;
    }
    if (body?.error?.message) return body.error.message;
    return err.code === "ERR_NETWORK" ? "Cannot reach the server" : err.message || fallback;
  }
  return err instanceof Error ? err.message : fallback;
}

export function getErrorCode(err: unknown): string | undefined {
  return axios.isAxiosError(err) ? (err.response?.data as ApiErrorBody | undefined)?.error?.code : undefined;
}
