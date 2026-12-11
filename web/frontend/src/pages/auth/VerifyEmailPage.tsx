import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { usePageTitle } from "@/hooks/useApi";
import { AuthLayout } from "@/layouts/AuthLayout";
import { api, getErrorMessage } from "@/services/api";

export default function VerifyEmailPage() {
  usePageTitle("Verify email");
  const [params] = useSearchParams();
  const token = params.get("token");
  const [state, setState] = useState<{ status: "loading" | "ok" | "error"; message?: string }>({ status: token ? "loading" : "error", message: token ? undefined : "Missing verification token." });
  const called = useRef(false); // the token is single-use: never send it twice (React StrictMode re-runs effects)
  useEffect(() => {
    if (!token || called.current) return;
    called.current = true;
    api.post("/auth/verify-email", { token })
      .then(() => setState({ status: "ok" }))
      .catch((e) => setState({ status: "error", message: getErrorMessage(e) }));
  }, [token]);
  return (
    <AuthLayout title="Email verification">
      {state.status === "loading" && <p className="text-sm text-muted-foreground">Verifying…</p>}
      {state.status === "ok" && <><p className="mb-4 text-sm">Your email is verified. Thanks!</p><Button asChild><Link to="/login">Continue</Link></Button></>}
      {state.status === "error" && <p className="text-sm text-destructive">{state.message}</p>}
    </AuthLayout>
  );
}
