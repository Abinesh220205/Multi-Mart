import { CheckCircle2 } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ErrorState, FullPageSpinner, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { useStore } from "@/context/StoreContext";
import { useGet, usePageTitle } from "@/hooks/useApi";
import { formatMoney } from "@/lib/utils";
import type { OrderDetail } from "@/types";

export default function OrderSuccessPage() {
  usePageTitle("Order placed");
  const { orderId = "" } = useParams();
  const { base } = useStore();
  const q = useGet<OrderDetail>(["order", orderId], `/orders/${orderId}`);
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data;
  return (
    <div className="mx-auto max-w-xl px-4 py-12 text-center">
      <CheckCircle2 className="mx-auto h-14 w-14 text-emerald-600" />
      <h1 className="mt-4 text-2xl font-bold">Thank you for your order!</h1>
      <p className="mt-1 text-muted-foreground">Order <b>{o.order_number}</b> has been placed. We've sent a confirmation to your email.</p>
      <div className="mt-6 space-y-2 rounded-lg border p-4 text-left text-sm">
        <div className="flex justify-between"><span className="text-muted-foreground">Status</span><StatusBadge status={o.status} /></div>
        <div className="flex justify-between"><span className="text-muted-foreground">Payment</span><span className="uppercase">{o.payment_method} · <StatusBadge status={o.payment_status} /></span></div>
        <div className="flex justify-between"><span className="text-muted-foreground">Items</span><span>{o.item_count}</span></div>
        <div className="flex justify-between border-t pt-2 text-base font-semibold"><span>Total</span><span>{formatMoney(o.total, o.currency)}</span></div>
      </div>
      <div className="mt-6 flex justify-center gap-3"><Button asChild><Link to={`${base}/account/orders/${o.id}`}>Track order</Link></Button><Button variant="outline" asChild><Link to={`${base}/products`}>Keep shopping</Link></Button></div>
    </div>
  );
}
