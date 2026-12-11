import { DollarSign, Package, ShoppingBag, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, PageHeader, StatCard, StatusBadge } from "@/components/common/feedback";
import { useAuth } from "@/context/AuthContext";
import { useGet, usePageTitle } from "@/hooks/useApi";
import { formatDate, formatMoney, titleCase } from "@/lib/utils";
import type { AnalyticsOverview } from "@/types";

export default function OverviewPage() {
  usePageTitle("Overview");
  const { session, can } = useAuth();
  const allowed = can("analytics:read");
  const q = useGet<AnalyticsOverview>(["analytics", "overview"], "/analytics/overview", undefined, { enabled: allowed });
  const d = q.data;
  const status = session?.tenant?.status;
  return (
    <>
      <PageHeader title={`Welcome, ${session?.user.full_name.split(" ")[0] ?? ""}`} description={session?.tenant?.name} />
      {status && status !== "active" && (
        <div className="mb-4 rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          Your store is <strong>{status}</strong>{status === "pending" ? " and awaiting approval by the platform. Customers can't see it yet." : ". Selling is disabled until the platform reactivates it."}
        </div>
      )}
      {!allowed ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground">Use the menu to work on your assigned orders, inventory and customers.</CardContent></Card>
      ) : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Revenue" value={d && formatMoney(d.total_revenue)} loading={!d} icon={DollarSign} hint={d ? `${formatMoney(d.revenue_this_month)} this month` : undefined} />
            <StatCard label="Orders" value={d?.total_orders} loading={!d} icon={ShoppingBag} hint={d ? `${d.orders_today} today` : undefined} />
            <StatCard label="Customers" value={d?.total_customers} loading={!d} icon={Users} />
            <StatCard label="Products" value={d?.total_products} loading={!d} icon={Package} hint={d ? `Avg order ${formatMoney(d.average_order_value)}` : undefined} />
          </div>
          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader className="flex-row items-center justify-between"><CardTitle>Recent orders</CardTitle><Link to="/dashboard/orders" className="text-sm text-primary hover:underline">View all</Link></CardHeader>
              <CardContent>
                {!d?.recent_orders.length ? <p className="text-sm text-muted-foreground">No orders yet.</p> : (
                  <ul className="divide-y">{d.recent_orders.map((o) => (
                    <li key={o.id}><Link to={`/dashboard/orders/${o.id}`} className="flex items-center justify-between gap-2 py-2.5 text-sm hover:bg-muted/50">
                      <span><span className="font-medium">{o.order_number}</span><span className="ml-2 text-muted-foreground">{o.customer_name} · {formatDate(o.placed_at)}</span></span>
                      <span className="flex items-center gap-3"><StatusBadge status={o.status} /><span className="font-medium">{formatMoney(o.total)}</span></span>
                    </Link></li>))}</ul>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Low stock</CardTitle></CardHeader>
              <CardContent>
                {!d?.low_stock_products.length ? <p className="text-sm text-muted-foreground">Stock levels look healthy.</p> : (
                  <ul className="space-y-2 text-sm">{d.low_stock_products.map((p) => <li key={p.product_id + p.name} className="flex justify-between gap-2"><span className="truncate">{p.name}</span><span className="font-medium text-amber-700">{p.available} left</span></li>)}</ul>
                )}
              </CardContent>
            </Card>
          </div>
          <Card className="mt-4">
            <CardHeader><CardTitle>Orders by status</CardTitle></CardHeader>
            <CardContent className="flex flex-wrap gap-4">
              {d && Object.keys(d.status_distribution).length === 0 && <p className="text-sm text-muted-foreground">No orders yet.</p>}
              {d && Object.entries(d.status_distribution).map(([s, n]) => <div key={s} className="flex items-center gap-2 text-sm"><StatusBadge status={s} /><span className="font-semibold">{n}</span><span className="sr-only">{titleCase(s)}</span></div>)}
            </CardContent>
          </Card>
        </>
      )}
    </>
  );
}
