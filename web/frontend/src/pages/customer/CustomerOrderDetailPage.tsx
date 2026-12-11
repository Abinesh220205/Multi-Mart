import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { ErrorState, FullPageSpinner, PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { startOnlinePayment } from "@/lib/payment";
import { formatDate, formatMoney, titleCase } from "@/lib/utils";
import { toast } from "sonner";
import { api, getErrorMessage } from "@/services/api";
import type { OrderDetail } from "@/types";
import { useQueryClient } from "@tanstack/react-query";

export default function CustomerOrderDetailPage() {
  const { orderId = "" } = useParams();
  usePageTitle("Order");
  const { base, store } = useStore();
  const { session } = useAuth();
  const qc = useQueryClient();
  const q = useGet<OrderDetail>(["order", orderId], `/orders/${orderId}`);
  const [cancel, setCancel] = useState(false);
  const [returning, setReturning] = useState(false);
  const [reason, setReason] = useState("");
  const [paying, setPaying] = useState(false);
  const refresh = [["order", orderId], ["orders"]];
  const cancelM = useApiMutation(() => api.post(`/orders/${orderId}/cancel`, { reason: "Cancelled by customer" }).then((r) => r.data), { invalidate: refresh, success: "Order cancelled", onSuccess: () => setCancel(false) });
  const returnM = useApiMutation(() => api.post(`/orders/${orderId}/return`, { reason }).then((r) => r.data), { invalidate: refresh, success: "Return requested", onSuccess: () => { setReturning(false); setReason(""); } });

  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data;
  const canCancel = ["PENDING", "CONFIRMED"].includes(o.status);
  const canReturn = o.status === "DELIVERED";
  const canPay = o.status === "PENDING" && o.payment_method === "razorpay" && o.payment_status !== "paid";
  const a = o.shipping_address ?? {};
  const pay = async () => {
    setPaying(true);
    try { await startOnlinePayment({ order: o, store, user: session?.user, onPaid: async () => { await qc.invalidateQueries({ queryKey: ["order", orderId] }); await qc.invalidateQueries({ queryKey: ["orders"] }); }, onAbandoned: () => { void qc.invalidateQueries({ queryKey: ["order", orderId] }); } }); }
    catch (e) { toast.error(getErrorMessage(e)); void qc.invalidateQueries({ queryKey: ["order", orderId] }); }
    finally { setPaying(false); }
  };
  return (
    <>
      <Link to={`${base}/account/orders`} className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="h-4 w-4" />My orders</Link>
      <PageHeader title={`Order ${o.order_number}`} description={`Placed ${formatDate(o.placed_at, true)}`}
        actions={<>{canPay && <Button loading={paying} onClick={pay}>Pay now</Button>}{canCancel && <Button variant="outline" onClick={() => setCancel(true)}>Cancel order</Button>}{canReturn && <Button variant="outline" onClick={() => setReturning(true)}>Request return</Button>}</>} />
      {canPay && o.expires_at && <p className="mb-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">Payment pending. This order is held until {formatDate(o.expires_at, true)} and is cancelled automatically if unpaid.</p>}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card><CardHeader><CardTitle>Items</CardTitle></CardHeader><CardContent>
            <ul className="divide-y">{o.items.map((i) => <li key={i.id} className="flex justify-between gap-3 py-3 text-sm"><div><p className="font-medium">{i.product_name}</p>{i.variant_name && i.variant_name !== "Default" && <p className="text-xs text-muted-foreground">{i.variant_name}</p>}<p className="text-xs text-muted-foreground">Qty {i.quantity} × {formatMoney(i.unit_price, o.currency)}</p></div><p className="font-medium">{formatMoney(i.line_total, o.currency)}</p></li>)}</ul>
            <dl className="mt-3 space-y-1 border-t pt-3 text-sm">
              <div className="flex justify-between"><dt className="text-muted-foreground">Subtotal</dt><dd>{formatMoney(o.subtotal, o.currency)}</dd></div>
              {Number(o.discount_total) > 0 && <div className="flex justify-between"><dt className="text-muted-foreground">Discount{o.coupon_code && ` (${o.coupon_code})`}</dt><dd>−{formatMoney(o.discount_total, o.currency)}</dd></div>}
              <div className="flex justify-between"><dt className="text-muted-foreground">Tax</dt><dd>{formatMoney(o.tax_total, o.currency)}</dd></div>
              <div className="flex justify-between"><dt className="text-muted-foreground">Shipping</dt><dd>{Number(o.shipping_total) === 0 ? "Free" : formatMoney(o.shipping_total, o.currency)}</dd></div>
              <div className="flex justify-between border-t pt-2 text-base font-semibold"><dt>Total</dt><dd>{formatMoney(o.total, o.currency)}</dd></div>
            </dl>
          </CardContent></Card>
          <Card><CardHeader><CardTitle>Tracking</CardTitle></CardHeader><CardContent>
            <ol className="space-y-3">{[...o.history].reverse().map((h, i) => <li key={i} className="flex gap-3 text-sm"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-primary" /><div><p><StatusBadge status={h.to_status} /><span className="ml-2 text-xs text-muted-foreground">{formatDate(h.created_at, true)}</span></p>{h.note && <p className="mt-0.5 text-muted-foreground">{h.note}</p>}</div></li>)}</ol>
          </CardContent></Card>
        </div>
        <div className="space-y-4">
          <Card><CardHeader><CardTitle>Summary</CardTitle></CardHeader><CardContent className="space-y-2 text-sm">
            <div className="flex justify-between"><span className="text-muted-foreground">Status</span><StatusBadge status={o.status} /></div>
            <div className="flex justify-between"><span className="text-muted-foreground">Payment</span><StatusBadge status={o.payment_status} /></div>
            <div className="flex justify-between"><span className="text-muted-foreground">Method</span><span className="uppercase">{o.payment_method}</span></div>
            {o.return_reason && <p className="rounded bg-muted p-2">Return reason: {o.return_reason}</p>}
          </CardContent></Card>
          {o.shipment && <Card><CardHeader><CardTitle>Shipment</CardTitle></CardHeader><CardContent className="space-y-1 text-sm"><p>{o.shipment.carrier ?? "Carrier pending"}</p>{o.shipment.tracking_number && (o.shipment.tracking_url ? <a href={o.shipment.tracking_url} target="_blank" rel="noreferrer" className="text-primary hover:underline">{o.shipment.tracking_number}</a> : <p>{o.shipment.tracking_number}</p>)}<p className="text-muted-foreground">{titleCase(o.shipment.status)}</p></CardContent></Card>}
          <Card><CardHeader><CardTitle>Delivering to</CardTitle></CardHeader><CardContent className="text-sm text-muted-foreground"><p className="font-medium text-foreground">{a.full_name}</p><p>{a.line1}{a.line2 ? `, ${a.line2}` : ""}</p><p>{a.city}, {a.state} {a.postal_code}</p><p>{a.phone}</p></CardContent></Card>
        </div>
      </div>
      <ConfirmDialog open={cancel} onOpenChange={setCancel} title="Cancel this order?" description={o.payment_status === "paid" ? "Your payment will be refunded by the store." : "This cannot be undone."} confirmLabel="Cancel order" destructive loading={cancelM.isPending} onConfirm={() => cancelM.mutate()} />
      <Dialog open={returning} onOpenChange={setReturning}>
        <DialogContent><DialogHeader><DialogTitle>Request a return</DialogTitle></DialogHeader>
          <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Tell us what went wrong (min 3 characters)" aria-label="Return reason" />
          <DialogFooter><Button disabled={reason.trim().length < 3} loading={returnM.isPending} onClick={() => returnM.mutate()}>Submit request</Button></DialogFooter></DialogContent>
      </Dialog>
    </>
  );
}
