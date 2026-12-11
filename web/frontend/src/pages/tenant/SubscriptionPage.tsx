import { Check } from "lucide-react";
import { useState } from "react";
import { DataTable } from "@/components/common/DataTable";
import { ErrorState, FullPageSpinner, PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { Plan, Subscription, SubscriptionPayment } from "@/types";
import { cn } from "@/utils/cn";

export default function SubscriptionPage() {
  usePageTitle("Subscription");
  const [cycle, setCycle] = useState<"monthly" | "yearly">("monthly");
  const sub = useGet<Subscription>(["subscription", "me"], "/subscriptions/me");
  const plans = useGet<Plan[]>(["plans"], "/subscriptions/plans");
  const pays = useGet<SubscriptionPayment[]>(["subscription", "payments"], "/subscriptions/me/payments");
  const change = useApiMutation((plan_code: string) => api.post("/subscriptions/me", { plan_code, billing_cycle: cycle }).then((r) => r.data),
    { invalidate: [["subscription"]], success: "Plan updated. Paid plans create an invoice for the platform to confirm." });
  if (sub.isLoading) return <FullPageSpinner />;
  if (sub.isError || !sub.data) return <ErrorState error={sub.error} onRetry={() => sub.refetch()} />;
  const s = sub.data;
  return (
    <>
      <PageHeader title="Subscription" description="Your plan, usage and invoices" />
      <Card className="mb-4"><CardContent className="grid gap-4 p-5 sm:grid-cols-4">
        <div><p className="text-xs text-muted-foreground">Current plan</p><p className="text-lg font-semibold">{s.plan.name}</p><StatusBadge status={s.status} /></div>
        <div><p className="text-xs text-muted-foreground">Renews / ends</p><p className="font-medium">{formatDate(s.current_period_end)}</p>{s.trial_ends_at && <p className="text-xs text-muted-foreground">Trial ends {formatDate(s.trial_ends_at)}</p>}</div>
        <div><p className="text-xs text-muted-foreground">Products</p><p className="font-medium">{s.products_used ?? 0} / {s.plan.max_products}</p></div>
        <div><p className="text-xs text-muted-foreground">Staff</p><p className="font-medium">{s.staff_used ?? 0} / {s.plan.max_staff}</p></div>
      </CardContent></Card>
      <div className="mb-3 flex items-center gap-2">
        <h2 className="font-semibold">Available plans</h2>
        <div className="ml-auto inline-flex rounded-md border p-0.5 text-sm">{(["monthly", "yearly"] as const).map((c) => <button key={c} type="button" onClick={() => setCycle(c)} className={cn("rounded px-3 py-1 capitalize", cycle === c ? "bg-primary text-primary-foreground" : "text-muted-foreground")}>{c}</button>)}</div>
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {plans.data?.map((p) => {
          const current = p.code === s.plan.code && cycle === s.billing_cycle;
          return (
            <Card key={p.id} className={cn(current && "border-primary ring-1 ring-primary")}>
              <CardHeader><CardTitle>{p.name}</CardTitle><p className="text-2xl font-bold">{formatMoney(cycle === "monthly" ? p.price_monthly : p.price_yearly)}<span className="text-sm font-normal text-muted-foreground">/{cycle === "monthly" ? "mo" : "yr"}</span></p></CardHeader>
              <CardContent className="space-y-3 text-sm">
                <p className="text-muted-foreground">{p.description}</p>
                <ul className="space-y-1"><li className="flex gap-2"><Check className="h-4 w-4 text-primary" />Up to {p.max_products} products</li><li className="flex gap-2"><Check className="h-4 w-4 text-primary" />{p.max_staff} staff accounts</li>{p.features.map((f) => <li key={f} className="flex gap-2"><Check className="h-4 w-4 text-primary" />{f}</li>)}</ul>
                <Button className="w-full" variant={current ? "outline" : "default"} disabled={current} loading={change.isPending && change.variables === p.code} onClick={() => change.mutate(p.code)}>{current ? "Current plan" : "Switch to this plan"}</Button>
              </CardContent>
            </Card>);
        })}
      </div>
      <h2 className="mb-2 mt-8 font-semibold">Invoices</h2>
      <DataTable query={pays} rowKey={(p) => p.id} emptyTitle="No invoices yet"
        columns={[{ header: "Date", cell: (p) => formatDate(p.created_at) }, { header: "Amount", cell: (p) => formatMoney(p.amount, p.currency) }, { header: "Status", cell: (p) => <StatusBadge status={p.status} /> }, { header: "Paid", hideOnMobile: true, cell: (p) => formatDate(p.paid_at) }]} />
    </>
  );
}
