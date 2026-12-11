import { ShoppingBag } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { SearchBar } from "@/components/common/SearchBar";
import { NativeSelect } from "@/components/ui/form-field";
import { useAuth } from "@/context/AuthContext";
import { useDebounced, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, formatMoney, ORDER_STATUSES, titleCase } from "@/lib/utils";
import type { OrderSummary } from "@/types";

export default function OrdersPage() {
  usePageTitle("Orders");
  const navigate = useNavigate();
  const { can, session } = useAuth();
  const assignedOnly = !can("orders:read") && can("orders:read_assigned");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [payment, setPayment] = useState("");
  const [mine, setMine] = useState(false);
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const query = usePaged<OrderSummary>(["orders"], "/orders", { q: dq, status, payment_status: payment, sort, assigned_to: mine ? session?.user.id : undefined, page, page_size: 15 });
  const reset = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1); };
  return (
    <>
      <PageHeader title={assignedOnly ? "My assigned orders" : "Orders"} description={assignedOnly ? "Orders assigned to you" : "Track and fulfil customer orders"} />
      <div className="mb-4 flex flex-col gap-2 lg:flex-row">
        <SearchBar value={q} onChange={reset(setQ)} placeholder="Order number or customer" />
        <NativeSelect className="lg:w-44" value={status} onChange={(e) => reset(setStatus)(e.target.value)} aria-label="Status"><option value="">All statuses</option>{ORDER_STATUSES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</NativeSelect>
        <NativeSelect className="lg:w-40" value={payment} onChange={(e) => reset(setPayment)(e.target.value)} aria-label="Payment status"><option value="">Any payment</option><option value="unpaid">Unpaid</option><option value="paid">Paid</option><option value="failed">Failed</option><option value="refunded">Refunded</option><option value="partially_refunded">Partially refunded</option></NativeSelect>
        <NativeSelect className="lg:w-44" value={sort} onChange={(e) => reset(setSort)(e.target.value)} aria-label="Sort"><option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="total_desc">Highest total</option><option value="total_asc">Lowest total</option></NativeSelect>
        {!assignedOnly && <label className="flex items-center gap-2 whitespace-nowrap text-sm"><input type="checkbox" className="h-4 w-4 accent-[hsl(var(--primary))]" checked={mine} onChange={(e) => reset(setMine)(e.target.checked)} />Assigned to me</label>}
      </div>
      <DataTable query={query} rowKey={(o) => o.id} onPage={setPage} emptyIcon={ShoppingBag} emptyTitle="No orders found" onRowClick={(o) => navigate(`/dashboard/orders/${o.id}`)}
        columns={[
          { header: "Order", cell: (o) => <div><p className="font-medium">{o.order_number}</p><p className="text-xs text-muted-foreground">{formatDate(o.placed_at, true)}</p></div> },
          { header: "Customer", hideOnMobile: true, cell: (o) => <div><p>{o.customer_name ?? "—"}</p><p className="text-xs text-muted-foreground">{o.customer_email}</p></div> },
          { header: "Items", hideOnMobile: true, cell: (o) => o.item_count },
          { header: "Total", cell: (o) => <span className="font-medium">{formatMoney(o.total, o.currency)}</span> },
          { header: "Payment", hideOnMobile: true, cell: (o) => <div><StatusBadge status={o.payment_status} /><p className="mt-0.5 text-xs uppercase text-muted-foreground">{o.payment_method}</p></div> },
          { header: "Status", cell: (o) => <StatusBadge status={o.status} /> },
        ]} />
    </>
  );
}
