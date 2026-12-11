import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorState, PageHeader, StatCard, StatusBadge } from "@/components/common/feedback";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/form-field";
import { useGet, usePageTitle } from "@/hooks/useApi";
import { formatMoney } from "@/lib/utils";
import type { AnalyticsOverview, ProductAnalytics, SalesSeries } from "@/types";

export default function AnalyticsPage() {
  usePageTitle("Analytics");
  const [range, setRange] = useState("daily:30");
  const [period, span] = range.split(":") as ["daily" | "monthly", string];
  const overview = useGet<AnalyticsOverview>(["analytics", "overview"], "/analytics/overview");
  const sales = useGet<SalesSeries>(["analytics", "sales"], "/analytics/sales", { period, span });
  const products = useGet<ProductAnalytics>(["analytics", "products"], "/analytics/products");
  if (overview.isError) return <ErrorState error={overview.error} onRetry={() => overview.refetch()} />;
  const o = overview.data;
  const series = (sales.data?.series ?? []).map((p) => ({ label: p.label, revenue: Number(p.revenue), orders: p.orders }));
  return (
    <>
      <PageHeader title="Analytics" description="Sales performance and product insights" actions={
        <NativeSelect className="w-44" value={range} onChange={(e) => setRange(e.target.value)} aria-label="Range">
          <option value="daily:7">Last 7 days</option><option value="daily:30">Last 30 days</option><option value="daily:90">Last 90 days</option><option value="monthly:12">Last 12 months</option>
        </NativeSelect>} />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total revenue" value={o && formatMoney(o.total_revenue)} loading={!o} />
        <StatCard label="This month" value={o && formatMoney(o.revenue_this_month)} loading={!o} />
        <StatCard label="Orders" value={o?.total_orders} loading={!o} hint={o ? `${o.orders_today} today` : undefined} />
        <StatCard label="Average order value" value={o && formatMoney(o.average_order_value)} loading={!o} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>Revenue</CardTitle></CardHeader><CardContent className="h-72">
          {sales.isError ? <ErrorState error={sales.error} /> : (
            <ResponsiveContainer width="100%" height="100%"><LineChart data={series}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="label" fontSize={11} minTickGap={24} /><YAxis fontSize={11} width={56} /><Tooltip formatter={(v: number) => formatMoney(v)} /><Line type="monotone" dataKey="revenue" stroke="hsl(var(--primary))" strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer>)}
        </CardContent></Card>
        <Card><CardHeader><CardTitle>Orders</CardTitle></CardHeader><CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%"><BarChart data={series}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="label" fontSize={11} minTickGap={24} /><YAxis allowDecimals={false} fontSize={11} width={30} /><Tooltip /><Bar dataKey="orders" fill="hsl(var(--primary))" radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer>
        </CardContent></Card>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2"><CardHeader><CardTitle>Best sellers</CardTitle></CardHeader><CardContent>
          {!products.data?.best_sellers.length ? <p className="text-sm text-muted-foreground">No sales yet.</p> : (
            <ul className="divide-y">{products.data.best_sellers.map((p, i) => <li key={p.product_id} className="flex items-center justify-between py-2 text-sm"><span><span className="mr-2 text-muted-foreground">{i + 1}.</span>{p.name}</span><span><span className="mr-4 text-muted-foreground">{p.units_sold} sold</span><span className="font-medium">{formatMoney(p.revenue)}</span></span></li>)}</ul>)}
        </CardContent></Card>
        <Card><CardHeader><CardTitle>Order status</CardTitle></CardHeader><CardContent className="space-y-2">
          {o && Object.entries(o.status_distribution).map(([s, n]) => <div key={s} className="flex items-center justify-between text-sm"><StatusBadge status={s} /><span className="font-semibold">{n}</span></div>)}
          {o && Object.keys(o.status_distribution).length === 0 && <p className="text-sm text-muted-foreground">No orders yet.</p>}
        </CardContent></Card>
      </div>
      <Card className="mt-4"><CardHeader><CardTitle>Low stock</CardTitle></CardHeader><CardContent>
        {!products.data?.low_stock.length ? <p className="text-sm text-muted-foreground">Nothing is running low.</p> : (
          <ul className="grid gap-2 sm:grid-cols-2">{products.data.low_stock.map((p) => <li key={p.product_id + p.name} className="flex justify-between rounded border p-2 text-sm"><span className="truncate">{p.name}</span><span className="font-medium text-amber-700">{p.available} / {p.threshold}</span></li>)}</ul>)}
      </CardContent></Card>
    </>
  );
}
