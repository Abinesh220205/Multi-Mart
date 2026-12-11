import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { DataTable } from "@/components/common/DataTable";
import { ErrorState, FullPageSpinner, PageHeader, StatCard, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useGet, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { CustomerDetail, OrderSummary } from "@/types";

export default function CustomerDetailPage() {
  const { id = "" } = useParams();
  usePageTitle("Customer");
  const navigate = useNavigate();
  const { can } = useAuth();
  const q = useGet<CustomerDetail>(["customer", id], `/customers/${id}`);
  const [page, setPage] = useState(1);
  const orders = usePaged<OrderSummary>(["orders", "customer", id], "/orders", { customer_id: id, page, page_size: 10 }, { enabled: can("orders:read") });
  const [notes, setNotes] = useState<string | null>(null);
  const upd = useApiMutation((body: { status?: "active" | "blocked"; notes?: string }) => api.patch(`/customers/${id}`, body).then((r) => r.data), { invalidate: [["customer", id], ["customers"]], success: "Customer updated" });
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const c = q.data;
  const manage = can("customers:manage");
  return (
    <>
      <Link to="/dashboard/customers" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="h-4 w-4" />Customers</Link>
      <PageHeader title={c.full_name} description={`${c.email}${c.phone ? ` · ${c.phone}` : ""} · joined ${formatDate(c.created_at)}`}
        actions={<>{<StatusBadge status={c.status} />}{manage && <Button variant={c.status === "active" ? "outline" : "default"} onClick={() => upd.mutate({ status: c.status === "active" ? "blocked" : "active" })} loading={upd.isPending}>{c.status === "active" ? "Block customer" : "Unblock"}</Button>}</>} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Orders" value={c.total_orders} />
        <StatCard label="Total spent" value={formatMoney(c.total_spent)} />
        <StatCard label="Last order" value={c.last_order_at ? formatDate(c.last_order_at) : "—"} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {can("orders:read") && <div><h2 className="mb-2 font-semibold">Orders</h2>
            <DataTable query={orders} rowKey={(o) => o.id} onPage={setPage} emptyTitle="No orders yet" onRowClick={(o) => navigate(`/dashboard/orders/${o.id}`)}
              columns={[{ header: "Order", cell: (o) => <span className="font-medium">{o.order_number}</span> }, { header: "Date", hideOnMobile: true, cell: (o) => formatDate(o.placed_at) }, { header: "Total", cell: (o) => formatMoney(o.total, o.currency) }, { header: "Status", cell: (o) => <StatusBadge status={o.status} /> }]} /></div>}
        </div>
        <div className="space-y-4">
          <Card><CardHeader><CardTitle>Addresses</CardTitle></CardHeader><CardContent className="space-y-3 text-sm">
            {c.addresses.length === 0 && <p className="text-muted-foreground">None saved.</p>}
            {c.addresses.map((a) => <div key={a.id}><p className="font-medium">{a.full_name}{a.is_default && <span className="ml-2 text-xs text-muted-foreground">default</span>}</p><p className="text-muted-foreground">{a.line1}, {a.city}, {a.state} {a.postal_code}</p></div>)}
          </CardContent></Card>
          {manage && <Card><CardHeader><CardTitle>Internal notes</CardTitle></CardHeader><CardContent className="space-y-2">
            <Textarea rows={4} value={notes ?? c.notes ?? ""} onChange={(e) => setNotes(e.target.value)} />
            <Button size="sm" disabled={notes === null} loading={upd.isPending} onClick={() => upd.mutate({ notes: notes ?? "" })}>Save notes</Button>
          </CardContent></Card>}
        </div>
      </div>
    </>
  );
}
