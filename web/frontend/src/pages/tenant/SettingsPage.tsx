import { useEffect } from "react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, NativeCheckbox } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { ErrorState, FullPageSpinner, PageHeader } from "@/components/common/feedback";
import { ImageUploader } from "@/components/common/ImageUploader";
import { STORE_LAYOUTS, layoutOf, type StoreLayout } from "@/lib/storeThemes";
import { cn } from "@/utils/cn";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { api } from "@/services/api";
import type { PaymentSettings, Tenant } from "@/types";

interface ProfileValues { name: string; email: string; phone: string; description: string; logo_url: string; currency: string }
interface StoreValues { theme_color: string; hero_title: string; hero_subtitle: string; announcement: string; footer_text: string }
interface ShipValues { tax_rate: string; shipping_flat_rate: string; free_shipping_threshold: string }
interface PayValues { razorpay_enabled: boolean; cod_enabled: boolean; razorpay_key_id: string; razorpay_key_secret: string; razorpay_webhook_secret: string }

function useSaveTenant(success: string) {
  const { reload } = useAuth();
  return useApiMutation((body: Record<string, unknown>) => api.patch<Tenant>("/tenants/me", body).then((r) => r.data), {
    invalidate: [["tenant"], ["store"]], success, onSuccess: () => { void reload(); },
  });
}

/** Logo and banner save the moment an image is uploaded or removed — no extra Save click needed. */
function Branding({ t }: { t: Tenant }) {
  const save = useSaveTenant("Branding updated");
  const banner = t.storefront.banner_url || t.storefront.hero_image || null;
  return (
    <Card><CardHeader><CardTitle>Brand images</CardTitle><CardDescription>Upload your logo and storefront banner. Changes go live immediately.</CardDescription></CardHeader>
      <CardContent className="grid gap-5 lg:grid-cols-2">
        <ImageUploader label="Store logo" value={t.logo_url} onChange={(url) => save.mutate({ logo_url: url })} hint="Square PNG or WebP (transparent background works best). Shown in your storefront header, dashboard and the MultiMart store list." />
        <ImageUploader shape="wide" label="Home page banner" value={banner} onChange={(url) => save.mutate({ storefront: { banner_url: url ?? "", hero_image: "" } })} hint="Wide image, about 1600 × 700 px, shown at the top of your storefront." />
      </CardContent></Card>
  );
}

function Profile({ t }: { t: Tenant }) {
  const { register, handleSubmit, reset } = useForm<ProfileValues>();
  useEffect(() => { reset({ name: t.name, email: t.email ?? "", phone: t.phone ?? "", description: t.description ?? "", logo_url: t.logo_url ?? "", currency: t.currency }); }, [t, reset]);
  const save = useSaveTenant("Profile saved");
  return (
    <Card><CardHeader><CardTitle>Store profile</CardTitle><CardDescription>Your storefront lives at <code>/store/{t.slug}</code></CardDescription></CardHeader><CardContent>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate({ name: v.name, email: v.email || null, phone: v.phone || null, description: v.description || null, currency: v.currency }))}>
        <Field label="Store name"><Input required {...register("name")} /></Field>
        <Field label="Contact email"><Input type="email" {...register("email")} /></Field>
        <Field label="Phone"><Input {...register("phone")} /></Field>
        <Field label="Currency" hint="3-letter code, e.g. INR, USD"><Input maxLength={3} className="uppercase" {...register("currency")} /></Field>
        <Field className="sm:col-span-2" label="Description"><Textarea rows={3} {...register("description")} /></Field>
        <div className="sm:col-span-2"><Button type="submit" loading={save.isPending}>Save profile</Button></div>
      </form>
    </CardContent></Card>
  );
}

function Storefront({ t }: { t: Tenant }) {
  const { register, handleSubmit, reset, watch } = useForm<StoreValues>();
  const [layout, setLayout] = useState<StoreLayout>(layoutOf(t.storefront));
  useEffect(() => {
    reset({ theme_color: t.storefront.theme_color ?? "#4f46e5", hero_title: t.storefront.hero_title ?? "", hero_subtitle: t.storefront.hero_subtitle ?? "", announcement: t.storefront.announcement ?? "", footer_text: t.storefront.footer_text ?? "" });
    setLayout(layoutOf(t.storefront));
  }, [t, reset]);
  const save = useSaveTenant("Storefront saved");
  const color = watch("theme_color");
  return (
    <Card><CardHeader><CardTitle>Storefront appearance</CardTitle></CardHeader><CardContent>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate({ storefront: { ...v, layout } }))}>
        <div className="sm:col-span-2">
          <p className="mb-2 text-sm font-medium">Storefront look</p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5" role="radiogroup" aria-label="Storefront look">
            {STORE_LAYOUTS.map((l) => (
              <button type="button" role="radio" aria-checked={layout === l.id} key={l.id} onClick={() => setLayout(l.id)}
                className={cn("overflow-hidden rounded-xl border-2 text-left transition-all hover:-translate-y-0.5 hover:shadow-soft", layout === l.id ? "border-primary ring-4 ring-primary/15" : "border-border")}>
                <div className="h-16" style={{ background: l.swatch }} />
                <div className="p-3"><p className="text-sm font-semibold">{l.label}</p><p className="mt-0.5 text-xs text-muted-foreground">{l.blurb}</p></div>
              </button>
            ))}
          </div>
        </div>
        <Field label="Brand colour"><div className="flex items-center gap-2"><input type="color" aria-label="Brand colour" className="h-10 w-14 cursor-pointer rounded border" value={/^#[0-9a-f]{6}$/i.test(color ?? "") ? color : "#4f46e5"} {...register("theme_color")} /><Input value={color ?? ""} readOnly className="w-28 font-mono" /></div></Field>
        <Field label="Announcement bar" hint="Shown at the top of every page"><Input {...register("announcement")} /></Field>
        <Field label="Hero title"><Input {...register("hero_title")} /></Field>
        <Field label="Hero subtitle"><Input {...register("hero_subtitle")} /></Field>
        <Field className="sm:col-span-2" label="Footer text"><Input {...register("footer_text")} /></Field>
        <div className="sm:col-span-2"><Button type="submit" loading={save.isPending}>Save appearance</Button></div>
      </form>
    </CardContent></Card>
  );
}

function ShippingTax({ t }: { t: Tenant }) {
  const { register, handleSubmit, reset } = useForm<ShipValues>();
  useEffect(() => reset({ tax_rate: t.tax_rate, shipping_flat_rate: t.shipping_flat_rate, free_shipping_threshold: t.free_shipping_threshold ?? "" }), [t, reset]);
  const save = useSaveTenant("Shipping & tax saved");
  return (
    <Card><CardHeader><CardTitle>Shipping & tax</CardTitle><CardDescription>Applied automatically at checkout — customers can't change these.</CardDescription></CardHeader><CardContent>
      <form className="grid gap-4 sm:grid-cols-3" onSubmit={handleSubmit((v) => save.mutate({
        tax_rate: Number(v.tax_rate || 0), shipping_flat_rate: Number(v.shipping_flat_rate || 0),
        ...(v.free_shipping_threshold === "" ? { clear_free_shipping_threshold: true } : { free_shipping_threshold: Number(v.free_shipping_threshold) }),
      }))}>
        <Field label="Tax rate (%)"><Input type="number" step="0.01" min="0" max="100" {...register("tax_rate")} /></Field>
        <Field label="Flat shipping fee"><Input type="number" step="0.01" min="0" {...register("shipping_flat_rate")} /></Field>
        <Field label="Free shipping over" hint="Blank = never free"><Input type="number" step="0.01" min="0" {...register("free_shipping_threshold")} /></Field>
        <div className="sm:col-span-3"><Button type="submit" loading={save.isPending}>Save</Button></div>
      </form>
    </CardContent></Card>
  );
}

function Payments() {
  const q = useGet<PaymentSettings>(["tenant", "payments"], "/tenants/me/payment-settings");
  const { register, handleSubmit, reset } = useForm<PayValues>();
  useEffect(() => { if (q.data) reset({ razorpay_enabled: q.data.razorpay_enabled, cod_enabled: q.data.cod_enabled, razorpay_key_id: q.data.razorpay_key_id ?? "", razorpay_key_secret: "", razorpay_webhook_secret: "" }); }, [q.data, reset]);
  const save = useApiMutation((v: PayValues) => {
    const body: Record<string, unknown> = { razorpay_enabled: v.razorpay_enabled, cod_enabled: v.cod_enabled, razorpay_key_id: v.razorpay_key_id || null };
    if (v.razorpay_key_secret) body.razorpay_key_secret = v.razorpay_key_secret;     // blank = keep the stored secret
    if (v.razorpay_webhook_secret) body.razorpay_webhook_secret = v.razorpay_webhook_secret;
    return api.put<PaymentSettings>("/tenants/me/payment-settings", body).then((r) => r.data);
  }, { invalidate: [["tenant", "payments"], ["store"]], success: "Payment settings saved" });
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data;
  return (
    <Card><CardHeader><CardTitle>Payments</CardTitle><CardDescription>Gateway mode: <b>{d.gateway_mode}</b>{d.gateway_mode === "mock" && " — no keys configured, payments are simulated (test only)."}</CardDescription></CardHeader><CardContent>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate(v))}>
        <label className="flex items-center gap-2 text-sm"><NativeCheckbox {...register("razorpay_enabled")} /> Accept online payments (Razorpay)</label>
        <label className="flex items-center gap-2 text-sm"><NativeCheckbox {...register("cod_enabled")} /> Accept cash on delivery</label>
        <Field label="Razorpay key ID"><Input autoComplete="off" placeholder="rzp_test_…" {...register("razorpay_key_id")} /></Field>
        <Field label="Razorpay key secret" hint={d.has_key_secret ? "A secret is stored. Leave blank to keep it." : "Stored encrypted"}><Input type="password" autoComplete="new-password" {...register("razorpay_key_secret")} /></Field>
        <Field className="sm:col-span-2" label="Webhook secret" hint={`Point your Razorpay webhook to ${d.webhook_url_path}${d.has_webhook_secret ? " · a secret is stored (leave blank to keep)" : ""}`}><Input type="password" autoComplete="new-password" {...register("razorpay_webhook_secret")} /></Field>
        <div className="sm:col-span-2"><Button type="submit" loading={save.isPending}>Save payment settings</Button></div>
      </form>
    </CardContent></Card>
  );
}

export default function SettingsPage() {
  usePageTitle("Settings");
  const q = useGet<Tenant>(["tenant", "me"], "/tenants/me");
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  return (
    <>
      <PageHeader title="Store settings" />
      <Tabs defaultValue="profile">
        <TabsList><TabsTrigger value="profile">Profile</TabsTrigger><TabsTrigger value="storefront">Storefront</TabsTrigger><TabsTrigger value="shipping">Shipping & tax</TabsTrigger><TabsTrigger value="payments">Payments</TabsTrigger></TabsList>
        <TabsContent value="profile" className="space-y-6"><Branding t={q.data} /><Profile t={q.data} /></TabsContent>
        <TabsContent value="storefront"><Storefront t={q.data} /></TabsContent>
        <TabsContent value="shipping"><ShippingTax t={q.data} /></TabsContent>
        <TabsContent value="payments"><Payments /></TabsContent>
      </Tabs>
    </>
  );
}
