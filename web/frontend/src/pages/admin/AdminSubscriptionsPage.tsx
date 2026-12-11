import { zodResolver } from "@hookform/resolvers/zod";
import { Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeCheckbox, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApiMutation, useGet, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { Plan, Subscription, SubscriptionPayment } from "@/types";

const planSchema = z.object({
  code: z.string().min(2).max(40).regex(/^[a-z0-9_-]+$/, "Lowercase letters, digits, - and _"),
  name: z.string().min(2).max(100),
  description: z.string().max(500).optional(),
  price_monthly: z.coerce.number().min(0),
  price_yearly: z.coerce.number().min(0),
  max_products: z.coerce.number().int().min(1),
  max_staff: z.coerce.number().int().min(0),
  features: z.string().optional(),
  is_active: z.boolean(),
});
type PlanValues = z.infer<typeof planSchema>;

function PlanDialog({ plan, open, onOpenChange }: { plan: Plan | null; open: boolean; onOpenChange: (o: boolean) => void }) {
  const { register, handleSubmit, formState: { errors } } = useForm<PlanValues>({
    resolver: zodResolver(planSchema),
    defaultValues: plan ? { code: plan.code, name: plan.name, description: plan.description ?? "", price_monthly: Number(plan.price_monthly), price_yearly: Number(plan.price_yearly), max_products: plan.max_products, max_staff: plan.max_staff, features: plan.features.join("\n"), is_active: plan.is_active }
      : { code: "", name: "", description: "", price_monthly: 0, price_yearly: 0, max_products: 100, max_staff: 3, features: "", is_active: true },
  });
  const mut = useApiMutation(async (v: PlanValues) => {
    const body = { ...v, description: v.description || null, features: (v.features ?? "").split("\n").map((s) => s.trim()).filter(Boolean) };
    if (plan) { const { code: _c, ...rest } = body; return (await api.patch(`/admin/plans/${plan.id}`, rest)).data; }
    return (await api.post("/admin/plans", body)).data;
  }, { invalidate: [["admin", "plans"]], success: plan ? "Plan updated" : "Plan created", onSuccess: () => onOpenChange(false) });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{plan ? `Edit ${plan.name}` : "New plan"}</DialogTitle></DialogHeader>
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={handleSubmit((v) => mut.mutate(v))} noValidate>
          <Field label="Code" error={errors.code?.message}><Input disabled={!!plan} {...register("code")} /></Field>
          <Field label="Name" error={errors.name?.message}><Input {...register("name")} /></Field>
          <Field label="Monthly price" error={errors.price_monthly?.message}><Input type="number" step="0.01" {...register("price_monthly")} /></Field>
          <Field label="Yearly price" error={errors.price_yearly?.message}><Input type="number" step="0.01" {...register("price_yearly")} /></Field>
          <Field label="Max products" error={errors.max_products?.message}><Input type="number" {...register("max_products")} /></Field>
          <Field label="Max staff" error={errors.max_staff?.message}><Input type="number" {...register("max_staff")} /></Field>
          <Field className="sm:col-span-2" label="Description"><Textarea rows={2} {...register("description")} /></Field>
          <Field className="sm:col-span-2" label="Features (one per line)"><Textarea rows={4} {...register("features")} /></Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2"><NativeCheckbox {...register("is_active")} /> Available for new subscriptions</label>
          <DialogFooter className="sm:col-span-2"><Button type="submit" loading={mut.isPending}>{plan ? "Save changes" : "Create plan"}</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function AdminSubscriptionsPage() {
  usePageTitle("Plans & billing");
  const [editing, setEditing] = useState<Plan | null>(null);
  const [dialog, setDialog] = useState(false);
  const [subPage, setSubPage] = useState(1);
  const [payPage, setPayPage] = useState(1);
  const [payStatus, setPayStatus] = useState("");
  const plans = useGet<Plan[]>(["admin", "plans"], "/admin/plans");
  const subs = usePaged<Subscription>(["admin", "subs"], "/admin/subscriptions", { page: subPage, page_size: 15 });
  const pays = usePaged<SubscriptionPayment>(["admin", "sub-payments"], "/admin/subscription-payments", { page: payPage, page_size: 15, status: payStatus });
  const setPay = useApiMutation((v: { id: string; status: "paid" | "failed" | "refunded" }) => api.patch(`/admin/subscription-payments/${v.id}`, { status: v.status }).then((r) => r.data),
    { invalidate: [["admin", "sub-payments"], ["admin", "subs"], ["admin", "analytics"]], success: "Payment updated" });

  return (
    <>
      <PageHeader title="Plans & billing" description="Subscription plans, tenant subscriptions and invoices" />
      <Tabs defaultValue="plans">
        <TabsList><TabsTrigger value="plans">Plans</TabsTrigger><TabsTrigger value="subs">Subscriptions</TabsTrigger><TabsTrigger value="payments">Invoices</TabsTrigger></TabsList>
        <TabsContent value="plans" className="space-y-3">
          <div className="flex justify-end"><Button onClick={() => { setEditing(null); setDialog(true); }}><Plus className="h-4 w-4" />New plan</Button></div>
          <DataTable query={plans} rowKey={(p) => p.id}
            columns={[
              { header: "Plan", cell: (p) => <div><p className="font-medium">{p.name}</p><p className="text-xs text-muted-foreground">{p.code}</p></div> },
              { header: "Monthly", cell: (p) => formatMoney(p.price_monthly) },
              { header: "Yearly", hideOnMobile: true, cell: (p) => formatMoney(p.price_yearly) },
              { header: "Limits", hideOnMobile: true, cell: (p) => `${p.max_products} products · ${p.max_staff} staff` },
              { header: "Status", cell: (p) => <StatusBadge status={p.is_active ? "active" : "inactive"} /> },
              { header: "", className: "text-right", cell: (p) => <Button size="icon" variant="ghost" aria-label={`Edit ${p.name}`} onClick={() => { setEditing(p); setDialog(true); }}><Pencil className="h-4 w-4" /></Button> },
            ]} />
        </TabsContent>
        <TabsContent value="subs">
          <DataTable query={subs} rowKey={(s) => s.id} onPage={setSubPage} emptyTitle="No subscriptions"
            columns={[
              { header: "Store", cell: (s) => <span className="font-medium">{s.tenant_name ?? s.tenant_id}</span> },
              { header: "Plan", cell: (s) => s.plan.name },
              { header: "Billing", hideOnMobile: true, cell: (s) => s.billing_cycle },
              { header: "Status", cell: (s) => <StatusBadge status={s.status} /> },
              { header: "Renews", hideOnMobile: true, cell: (s) => formatDate(s.current_period_end) },
              { header: "Usage", hideOnMobile: true, cell: (s) => `${s.products_used ?? 0}/${s.plan.max_products} products` },
            ]} />
        </TabsContent>
        <TabsContent value="payments" className="space-y-3">
          <NativeSelect className="w-44" value={payStatus} onChange={(e) => { setPayStatus(e.target.value); setPayPage(1); }} aria-label="Invoice status">
            <option value="">All statuses</option><option value="pending">Pending</option><option value="paid">Paid</option><option value="failed">Failed</option><option value="refunded">Refunded</option>
          </NativeSelect>
          <DataTable query={pays} rowKey={(p) => p.id} onPage={setPayPage} emptyTitle="No invoices"
            columns={[
              { header: "Store", cell: (p) => <span className="font-medium">{p.tenant_name ?? "—"}</span> },
              { header: "Amount", cell: (p) => formatMoney(p.amount, p.currency) },
              { header: "Status", cell: (p) => <StatusBadge status={p.status} /> },
              { header: "Created", hideOnMobile: true, cell: (p) => formatDate(p.created_at) },
              { header: "Paid", hideOnMobile: true, cell: (p) => formatDate(p.paid_at) },
              { header: "", className: "text-right", cell: (p) => p.status === "pending" ? (
                <div className="flex justify-end gap-2"><Button size="sm" onClick={() => setPay.mutate({ id: p.id, status: "paid" })}>Mark paid</Button><Button size="sm" variant="outline" onClick={() => setPay.mutate({ id: p.id, status: "failed" })}>Fail</Button></div>) : null },
            ]} />
        </TabsContent>
      </Tabs>
      {dialog && <PlanDialog key={editing?.id ?? "new"} plan={editing} open={dialog} onOpenChange={setDialog} />}
    </>
  );
}
