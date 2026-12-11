import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";
import { StoreAvatar } from "@/components/brand/Logo";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { usePageTitle } from "@/hooks/useApi";
import { api, getErrorMessage } from "@/services/api";

const loginSchema = z.object({ email: z.string().email("Enter a valid email"), password: z.string().min(1, "Password is required") });
const registerSchema = z.object({
  full_name: z.string().min(2, "Enter your name"), email: z.string().email("Enter a valid email"), phone: z.string().max(30).optional(),
  password: z.string().min(8, "At least 8 characters").regex(/[A-Za-z]/, "Include a letter").regex(/\d/, "Include a digit"),
});

function Shell({ title, children, footer }: { title: string; children: React.ReactNode; footer: React.ReactNode }) {
  const { store } = useStore();
  return (
    <div className="mx-auto flex max-w-md flex-col px-4 py-14">
      <div className="mb-6 flex flex-col items-center text-center">
        {store && <StoreAvatar name={store.name} logoUrl={store.logo_url} color={store.storefront.theme_color} className="mb-3 h-16 w-16 text-lg" />}
        {store && <p className="text-sm font-medium text-muted-foreground">{store.name}</p>}
      </div>
      <div className="reveal rounded-2xl border bg-card p-6 shadow-soft sm:p-8"><h1 className="mb-6 text-2xl font-bold">{title}</h1>{children}</div>
      <p className="mt-4 text-center text-sm text-muted-foreground">{footer}</p>
    </div>
  );
}

export function StoreLoginPage() {
  usePageTitle("Sign in");
  const { base, store } = useStore();
  const { login, session } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof loginSchema>>({ resolver: zodResolver(loginSchema) });
  if (session?.role === "customer") return <Navigate to={from ?? base} replace />;
  return (
    <Shell title={`Sign in to ${store?.name ?? "the store"}`} footer={<>New here? <Link to={`${base}/register`} state={{ from }} className="font-medium text-primary hover:underline">Create an account</Link></>}>
      <form className="space-y-4" noValidate onSubmit={handleSubmit(async (v) => {
        try {
          const s = await login(v.email, v.password);
          if (s.role !== "customer") { toast.info("You're signed in as store staff — use the dashboard for management."); navigate("/dashboard"); return; }
          navigate(from ?? base, { replace: true });
        } catch (e) { toast.error(getErrorMessage(e)); }
      })}>
        <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
        <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="current-password" {...register("password")} /></Field>
        <div className="text-right text-sm"><Link to={`${base}/forgot-password`} className="text-primary hover:underline">Forgot password?</Link></div>
        <Button type="submit" className="w-full" loading={isSubmitting}>Sign in</Button>
      </form>
    </Shell>
  );
}

export function StoreRegisterPage() {
  usePageTitle("Create account");
  const { base, store } = useStore();
  const { login } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof registerSchema>>({ resolver: zodResolver(registerSchema) });
  return (
    <Shell title={`Join ${store?.name ?? "the store"}`} footer={<>Already have an account? <Link to={`${base}/login`} state={{ from }} className="font-medium text-primary hover:underline">Sign in</Link></>}>
      <form className="space-y-4" noValidate onSubmit={handleSubmit(async (v) => {
        try {
          await api.post("/auth/register", { ...v, phone: v.phone || null, account_type: "customer" });
          await login(v.email, v.password);
          toast.success("Welcome!");
          navigate(from ?? base, { replace: true });
        } catch (e) { toast.error(getErrorMessage(e)); }
      })}>
        <Field label="Full name" error={errors.full_name?.message}><Input autoComplete="name" {...register("full_name")} /></Field>
        <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
        <Field label="Phone (optional)" error={errors.phone?.message}><Input type="tel" autoComplete="tel" {...register("phone")} /></Field>
        <Field label="Password" error={errors.password?.message} hint="8+ characters with a letter and a digit"><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
        <Button type="submit" className="w-full" loading={isSubmitting}>Create account</Button>
      </form>
    </Shell>
  );
}
