import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { usePageTitle } from "@/hooks/useApi";
import { AuthLayout } from "@/layouts/AuthLayout";
import { api, getErrorMessage } from "@/services/api";
import { toast } from "sonner";

/** Used for both platform (/forgot-password) and storefront (/store/:slug/forgot-password). */
export default function ForgotPasswordPage() {
  usePageTitle("Reset password");
  const { slug } = useParams();
  const [sent, setSent] = useState(false);
  const { register, handleSubmit, formState: { isSubmitting } } = useForm<{ email: string }>();
  const back = slug ? `/store/${slug}/login` : "/login";
  return (
    <AuthLayout title="Forgot your password?" subtitle="We'll email you a link to set a new one." footer={<Link to={back} className="text-primary hover:underline">Back to sign in</Link>}>
      {sent ? (
        <p className="text-sm">If an account exists for that email, a reset link is on its way.</p>
      ) : (
        <form className="space-y-4" onSubmit={handleSubmit(async (v) => { try { await api.post("/auth/forgot-password", v); setSent(true); } catch (e) { toast.error(getErrorMessage(e)); } })}>
          <Field label="Email"><Input type="email" required autoComplete="email" {...register("email", { required: true })} /></Field>
          <Button type="submit" className="w-full" loading={isSubmitting}>Send reset link</Button>
        </form>
      )}
    </AuthLayout>
  );
}
