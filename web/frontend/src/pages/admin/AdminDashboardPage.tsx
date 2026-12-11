import { Building2, DollarSign, ShoppingBag, Users } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, PageHeader, StatCard, StatusBadge } from "@/components/common/feedback";
import { useGet, usePageTitle } from "@/hooks/useApi";
import { formatMoney, titleCase } from "@/lib/utils";
import type { PlatformOverview } from "@/types";

export default function AdminDashboardPage() {
  usePageTitle("Platform overview");
  const q = useGet<PlatformOverview>(["admin", "analytics"], "/admin/analytics");
  const d = q.data;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const monthly = (d?.monthly ?? []).map((m) => ({ month: m.month, revenue: Number(m.subscription_revenue), signups: m.new_tenants }));
  return (
    <>
      <PageHeader title="Platform overview" description="Across all stores" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Stores" value={d?.total_tenants} loading={!d} icon={Building2} hint={d ? `${d.tenants_by_status.active ?? 0} active · ${d.tenants_by_status.pending ?? 0} pending · ${d.tenants_by_status.suspended ?? 0} suspended` : undefined} />
        <StatCard label="Gross merchandise value" value={d && formatMoney(d.gross_merchandise_value)} loading={!d} icon={DollarSign} />
        <StatCard label="Orders" value={d?.total_orders} loading={!d} icon={ShoppingBag} />
        <StatCard label="Customers" value={d?.total_customers} loading={!d} icon={Users} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Subscription revenue (monthly)</CardTitle></CardHeader>
          <CardContent className="h-64">
            {monthly.length === 0 ? <p className="py-16 text-center text-sm text-muted-foreground">No paid subscriptions yet.</p> : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={monthly}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" fontSize={12} /><YAxis fontSize={12} width={50} /><Tooltip formatter={(v: number) => formatMoney(v)} />
                  <Line type="monotone" dataKey="revenue" stroke="hsl(var(--primary))" strokeWidth={2} dot={false} /></LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>New stores (monthly)</CardTitle></CardHeader>
          <CardContent className="h-64">
            {monthly.length === 0 ? <p className="py-16 text-center text-sm text-muted-foreground">No data yet.</p> : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthly}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" fontSize={12} /><YAxis allowDecimals={false} fontSize={12} width={30} /><Tooltip />
                  <Bar dataKey="signups" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} /></BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Top stores by revenue</CardTitle></CardHeader>
          <CardContent>
            {d?.top_tenants.length ? <ul className="divide-y">{d.top_tenants.map((t) => <li key={t.id} className="flex items-center justify-between py-2 text-sm"><span>{t.name}<span className="ml-2 text-xs text-muted-foreground">{t.orders} orders</span></span><span className="font-medium">{formatMoney(t.revenue)}</span></li>)}</ul> : <p className="text-sm text-muted-foreground">No sales yet.</p>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Platform revenue</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex justify-between"><span className="text-muted-foreground">Collected</span><span className="font-semibold">{d && formatMoney(d.platform_revenue)}</span></div>
            <div className="flex justify-between"><span className="text-muted-foreground">Awaiting payment</span><span className="font-semibold">{d && formatMoney(d.pending_revenue)}</span></div>
            <div className="flex flex-wrap gap-2 pt-2">{d && Object.entries(d.subscriptions_by_status).map(([k, v]) => <span key={k} className="inline-flex items-center gap-1"><StatusBadge status={k} /><span className="text-xs text-muted-foreground">{v}</span></span>)}</div>
            <p className="sr-only">{titleCase("subscriptions")}</p>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
