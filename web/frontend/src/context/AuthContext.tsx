import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { api, readSession, scopeFromPath, writeSession, type Scope } from "@/services/api";
import type { Session } from "@/types";

interface AuthValue {
  scope: Scope;
  session: Session | null;
  isAuthenticated: boolean;
  role: Session["role"] | null;
  can: (permission: string) => boolean;
  login: (email: string, password: string) => Promise<Session>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const scope = scopeFromPath(pathname);
  const [session, setSession] = useState<Session | null>(() => readSession(scope));

  useEffect(() => {
    setSession(readSession(scope));
    const sync = () => setSession(readSession(scope));
    window.addEventListener("auth:changed", sync);
    window.addEventListener("storage", sync);
    return () => { window.removeEventListener("auth:changed", sync); window.removeEventListener("storage", sync); };
  }, [scope]);

  const login = useCallback(async (email: string, password: string) => {
    const { data } = await api.post<Session>("/auth/login", { email, password }, { _scope: scope });
    writeSession(scope, data);
    return data;
  }, [scope]);

  const logout = useCallback(async () => {
    const current = readSession(scope);
    try { if (current) await api.post("/auth/logout", { refresh_token: current.refresh_token }, { _scope: scope }); } catch { /* best effort */ }
    writeSession(scope, null);
  }, [scope]);

  const reload = useCallback(async () => {
    const { data } = await api.get("/auth/me", { _scope: scope });
    const current = readSession(scope);
    if (current) writeSession(scope, { ...current, user: data.user, role: data.role, permissions: data.permissions, tenant: data.tenant });
  }, [scope]);

  const value = useMemo<AuthValue>(() => ({
    scope, session, isAuthenticated: !!session, role: session?.role ?? null,
    can: (p) => session?.role === "owner" || session?.role === "super_admin" || !!session?.permissions.includes(p),
    login, logout, reload,
  }), [scope, session, login, logout, reload]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
