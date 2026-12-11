import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { AuthLayout } from "@/layouts/AuthLayout";
import { homeFor } from "@/routes/guards";
import { getErrorMessage } from "@/services/api";
import { toast } from "sonner";
import { usePageTitle } from "@/hooks/useApi";

const schema = z.object({ email: z.string().email("Enter a valid email"), password: z.string().min(1, "Password is required") });
type Values = z.infer<typeof schema>;

/** Platform login (admin / owner / staff). Storefront login lives in pages/storefront. */
export default function LoginPage() {
  usePageTitle("Sign in");
  const { login, session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Values>({ resolver: zodResolver(schema) });

  if (session && session.role !== "customer") return <Navigate to={homeFor(session.role)} replace />;

  const onSubmit = async (v: Values) => {
    try {
      const s = await login(v.email, v.password);
      if (s.role === "customer") { toast.error("Customer accounts sign in from the store's own page."); return; }
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from && from.startsWith(homeFor(s.role)) ? from : homeFor(s.role), { replace: true });
    } catch (e) {
      toast.error(getErrorMessage(e));
    }
  };

  return (
    <AuthLayout title="Sign in" subtitle="Store owners, staff and platform admins" footer={<>New business? <Link to="/register" className="font-medium text-primary hover:underline">Create your store</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
        <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="current-password" {...register("password")} /></Field>
        <div className="text-right text-sm"><Link to="/forgot-password" className="text-primary hover:underline">Forgot password?</Link></div>
        <Button type="submit" className="w-full" loading={isSubmitting}>Sign in</Button>
      </form>
    </AuthLayout>
  );
}
