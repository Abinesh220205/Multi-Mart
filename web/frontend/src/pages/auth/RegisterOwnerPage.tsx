import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { usePageTitle } from "@/hooks/useApi";
import { AuthLayout } from "@/layouts/AuthLayout";
import { api, getErrorMessage } from "@/services/api";
import { slugify } from "@/lib/utils";

const schema = z.object({
  full_name: z.string().min(2, "Enter your name"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "At least 8 characters").regex(/[A-Za-z]/, "Include a letter").regex(/\d/, "Include a digit"),
  store_name: z.string().min(2, "Enter a store name").max(150),
  slug: z.string().min(3, "At least 3 characters").max(63).regex(/^[a-z0-9]+(-[a-z0-9]+)*$/, "Lowercase letters, digits and hyphens only"),
  phone: z.string().max(30).optional(),
  description: z.string().max(2000).optional(),
});
type Values = z.infer<typeof schema>;

export default function RegisterOwnerPage() {
  usePageTitle("Create your store");
  const { login } = useAuth();
  const navigate = useNavigate();
  const { register, handleSubmit, setValue, formState: { errors, isSubmitting, touchedFields } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    try {
      await api.post("/auth/register", { email: v.email, password: v.password, full_name: v.full_name, phone: v.phone || null, account_type: "owner" });
      await login(v.email, v.password);
      await api.post("/tenants", { name: v.store_name, slug: v.slug, email: v.email, phone: v.phone || null, description: v.description || null });
      toast.success("Store created. It becomes visible once the platform approves it.");
      navigate("/dashboard", { replace: true });
    } catch (e) {
      toast.error(getErrorMessage(e));
    }
  };

  return (
    <AuthLayout title="Create your store" subtitle="Set up your owner account and storefront" footer={<>Already have an account? <Link to="/login" className="font-medium text-primary hover:underline">Sign in</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Field label="Your name" error={errors.full_name?.message}><Input autoComplete="name" {...register("full_name")} /></Field>
        <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
        <Field label="Password" error={errors.password?.message} hint="8+ characters with a letter and a digit"><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
        <Field label="Store name" error={errors.store_name?.message}>
          <Input {...register("store_name", { onChange: (e) => { if (!touchedFields.slug) setValue("slug", slugify(e.target.value), { shouldValidate: false }); } })} />
        </Field>
        <Field label="Store URL" error={errors.slug?.message} hint="Your storefront will live at /store/<this-name>"><Input {...register("slug")} /></Field>
        <Field label="Phone (optional)" error={errors.phone?.message}><Input type="tel" {...register("phone")} /></Field>
        <Field label="Description (optional)" error={errors.description?.message}><Textarea rows={3} {...register("description")} /></Field>
        <Button type="submit" className="w-full" loading={isSubmitting}>Create store</Button>
      </form>
    </AuthLayout>
  );
}
