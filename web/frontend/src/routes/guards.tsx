import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import type { Role } from "@/types";

export function homeFor(role: Role | null): string {
  return role === "super_admin" ? "/admin" : role === "owner" || role === "staff" ? "/dashboard" : "/";
}

/** Requires a signed-in user with one of the given roles; otherwise redirects to the right login. */
export function RequireRole({ roles, loginPath = "/login" }: { roles: Role[]; loginPath?: string }) {
  const { session } = useAuth();
  const location = useLocation();
  if (!session) return <Navigate to={loginPath} replace state={{ from: location.pathname }} />;
  if (!roles.includes(session.role)) return <Navigate to={homeFor(session.role)} replace />;
  return <Outlet />;
}
