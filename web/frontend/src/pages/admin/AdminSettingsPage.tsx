import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Field, NativeCheckbox } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { ErrorState, FullPageSpinner, PageHeader } from "@/components/common/feedback";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { api } from "@/services/api";

interface Values { platform_name: string; support_email: string; default_currency: string; trial_days: number; allow_signups: boolean; maintenance_mode: boolean }

export default function AdminSettingsPage() {
  usePageTitle("Platform settings");
  const q = useGet<Partial<Values>>(["admin", "settings"], "/admin/settings");
  const { register, handleSubmit, reset } = useForm<Values>();
  useEffect(() => {
    if (q.data) reset({ platform_name: q.data.platform_name ?? "", support_email: q.data.support_email ?? "", default_currency: q.data.default_currency ?? "INR", trial_days: Number(q.data.trial_days ?? 14), allow_signups: q.data.allow_signups ?? true, maintenance_mode: q.data.maintenance_mode ?? false });
  }, [q.data, reset]);
  const save = useApiMutation((v: Values) => api.put("/admin/settings", { settings: { ...v, trial_days: Number(v.trial_days) } }).then((r) => r.data), { invalidate: [["admin", "settings"]], success: "Settings saved" });
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  return (
    <>
      <PageHeader title="Platform settings" />
      <Card className="max-w-2xl">
        <CardHeader><CardTitle>General</CardTitle></CardHeader>
        <CardContent>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate(v))}>
            <Field label="Platform name"><Input {...register("platform_name")} /></Field>
            <Field label="Support email"><Input type="email" {...register("support_email")} /></Field>
            <Field label="Default currency"><Input maxLength={3} {...register("default_currency")} /></Field>
            <Field label="Trial length (days)"><Input type="number" min={0} {...register("trial_days")} /></Field>
            <label className="flex items-center gap-2 text-sm"><NativeCheckbox {...register("allow_signups")} /> Allow new store sign-ups</label>
            <label className="flex items-center gap-2 text-sm"><NativeCheckbox {...register("maintenance_mode")} /> Maintenance mode</label>
            <div className="sm:col-span-2"><Button type="submit" loading={save.isPending}>Save settings</Button></div>
          </form>
        </CardContent>
      </Card>
    </>
  );
}
