import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/common/feedback";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, usePageTitle } from "@/hooks/useApi";
import { api } from "@/services/api";

/** Profile + password for the signed-in user. Used by the admin and store dashboards and the customer area. */
export function AccountForms({ bare }: { bare?: boolean }) {
  const { session, reload } = useAuth();
  const profile = useForm<{ full_name: string; phone: string }>({ defaultValues: { full_name: session?.user.full_name ?? "", phone: session?.user.phone ?? "" } });
  const pw = useForm<{ current_password: string; new_password: string; confirm: string }>();
  const saveProfile = useApiMutation((v: { full_name: string; phone: string }) => api.patch("/auth/me", { full_name: v.full_name, phone: v.phone || null }).then((r) => r.data), { success: "Profile updated", onSuccess: () => { void reload(); } });
  const savePw = useApiMutation((v: { current_password: string; new_password: string }) => api.post("/auth/change-password", v).then((r) => r.data), { success: "Password changed", onSuccess: () => pw.reset() });
  return (
    <div className={bare ? "space-y-4" : "grid max-w-4xl gap-4 md:grid-cols-2"}>
      <Card><CardHeader><CardTitle>Profile</CardTitle></CardHeader><CardContent>
        <form className="space-y-3" onSubmit={profile.handleSubmit((v) => saveProfile.mutate(v))}>
          <Field label="Email"><Input value={session?.user.email ?? ""} disabled /></Field>
          <Field label="Full name"><Input required {...profile.register("full_name")} /></Field>
          <Field label="Phone"><Input type="tel" {...profile.register("phone")} /></Field>
          <Button type="submit" loading={saveProfile.isPending}>Save profile</Button>
        </form>
      </CardContent></Card>
      <Card><CardHeader><CardTitle>Change password</CardTitle></CardHeader><CardContent>
        <form className="space-y-3" onSubmit={pw.handleSubmit((v) => savePw.mutate({ current_password: v.current_password, new_password: v.new_password }))}>
          <Field label="Current password"><Input type="password" autoComplete="current-password" required {...pw.register("current_password")} /></Field>
          <Field label="New password" error={pw.formState.errors.new_password?.message} hint="8+ characters with a letter and a digit"><Input type="password" autoComplete="new-password" {...pw.register("new_password", { required: "Required", minLength: { value: 8, message: "At least 8 characters" } })} /></Field>
          <Field label="Confirm new password" error={pw.formState.errors.confirm?.message}><Input type="password" autoComplete="new-password" {...pw.register("confirm", { validate: (v, f) => v === f.new_password || "Passwords do not match" })} /></Field>
          <Button type="submit" loading={savePw.isPending}>Update password</Button>
        </form>
      </CardContent></Card>
    </div>
  );
}

export default function AccountPage() {
  usePageTitle("My account");
  return <><PageHeader title="My account" /><AccountForms /></>;
}
