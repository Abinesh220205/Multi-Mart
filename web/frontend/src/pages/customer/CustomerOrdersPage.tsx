import { Package } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { DataTable } from "@/components/common/DataTable";
import { Button } from "@/components/ui/button";
import { useStore } from "@/context/StoreContext";
import { usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import type { OrderSummary } from "@/types";

export default function CustomerOrdersPage() {
  usePageTitle("My orders");
  const { base } = useStore();
  const [page, setPage] = useState(1);
  const query = usePaged<OrderSummary>(["orders", "mine"], "/orders", { page, page_size: 10 });
  return (
    <>
      <PageHeader title="My orders" />
      <DataTable query={query} rowKey={(o) => o.id} onPage={setPage} emptyIcon={Package} emptyTitle="No orders yet" emptyAction={<Button asChild><Link to={`${base}/products`}>Start shopping</Link></Button>}
        columns={[
          { header: "Order", cell: (o) => <Link className="font-medium text-primary hover:underline" to={`${base}/account/orders/${o.id}`}>{o.order_number}</Link> },
          { header: "Placed", hideOnMobile: true, cell: (o) => formatDate(o.placed_at) },
          { header: "Items", hideOnMobile: true, cell: (o) => o.item_count },
          { header: "Total", cell: (o) => formatMoney(o.total, o.currency) },
          { header: "Payment", hideOnMobile: true, cell: (o) => <StatusBadge status={o.payment_status} /> },
          { header: "Status", cell: (o) => <StatusBadge status={o.status} /> },
        ]} />
    </>
  );
}
