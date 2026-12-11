import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { usePageTitle } from "@/hooks/useApi";
import { AuthLayout } from "@/layouts/AuthLayout";
import { api, getErrorMessage } from "@/services/api";

export default function ResetPasswordPage() {
  usePageTitle("Choose a new password");
  const [params] = useSearchParams();
  const { slug } = useParams();
  const navigate = useNavigate();
  const token = params.get("token") ?? "";
  const login = slug ? `/store/${slug}/login` : "/login";
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ password: string; confirm: string }>();
  if (!token) return <AuthLayout title="Invalid link" subtitle="This reset link is missing its token."><Link to={login} className="text-primary hover:underline">Back to sign in</Link></AuthLayout>;
  return (
    <AuthLayout title="Choose a new password">
      <form className="space-y-4" onSubmit={handleSubmit(async (v) => {
        try { await api.post("/auth/reset-password", { token, new_password: v.password }); toast.success("Password updated. Please sign in."); navigate(login, { replace: true }); }
        catch (e) { toast.error(getErrorMessage(e)); }
      })}>
        <Field label="New password" error={errors.password?.message} hint="8+ characters with a letter and a digit">
          <Input type="password" autoComplete="new-password" {...register("password", { required: "Required", minLength: { value: 8, message: "At least 8 characters" } })} />
        </Field>
        <Field label="Confirm password" error={errors.confirm?.message}>
          <Input type="password" autoComplete="new-password" {...register("confirm", { validate: (v, f) => v === f.password || "Passwords do not match" })} />
        </Field>
        <Button type="submit" className="w-full" loading={isSubmitting}>Update password</Button>
      </form>
    </AuthLayout>
  );
}
