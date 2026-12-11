import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ErrorState, FullPageSpinner, PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { formatDate, formatMoney, NEXT_STATUSES, titleCase } from "@/lib/utils";
import { api } from "@/services/api";
import type { Employee, OrderDetail } from "@/types";

function StatusDialog({ order, target, onClose }: { order: OrderDetail; target: string; onClose: () => void }) {
  const [note, setNote] = useState("");
  const [carrier, setCarrier] = useState("");
  const [tracking, setTracking] = useState("");
  const [url, setUrl] = useState("");
  const mut = useApiMutation(() => api.patch(`/orders/${order.id}/status`, {
    status: target, note: note || null,
    ...(target === "SHIPPED" ? { carrier: carrier || null, tracking_number: tracking || null, tracking_url: url || null } : {}),
  }).then((r) => r.data), { invalidate: [["order", order.id], ["orders"], ["inventory"], ["analytics"]], success: `Order marked ${titleCase(target)}`, onSuccess: onClose });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Mark as {titleCase(target)}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          {target === "SHIPPED" && <>
            <Field label="Carrier"><Input value={carrier} onChange={(e) => setCarrier(e.target.value)} placeholder="e.g. Delhivery" /></Field>
            <Field label="Tracking number"><Input value={tracking} onChange={(e) => setTracking(e.target.value)} /></Field>
            <Field label="Tracking URL"><Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" /></Field>
          </>}
          {target === "CANCELLED" && <p className="text-sm text-muted-foreground">Reserved stock is released and any coupon usage is returned.</p>}
          <Field label="Note (visible in history)"><Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        </div>
        <DialogFooter><Button variant={target === "CANCELLED" ? "destructive" : "default"} loading={mut.isPending} onClick={() => mut.mutate()}>Confirm</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function RefundDialog({ order, onClose }: { order: OrderDetail; onClose: () => void }) {
  const [reason, setReason] = useState("");
  const mut = useApiMutation(() => api.post(`/payments/orders/${order.id}/refund`, { reason: reason || "Refund requested" }).then((r) => r.data), { invalidate: [["order", order.id], ["orders"], ["payments"]], success: "Refund issued", onSuccess: onClose });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Refund {formatMoney(order.total, order.currency)}</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">The full paid amount is returned through the payment gateway. This cannot be undone.</p>
        <Field label="Reason"><Textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
        <DialogFooter><Button variant="destructive" loading={mut.isPending} onClick={() => mut.mutate()}>Issue refund</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function OrderDetailPage() {
  const { id = "" } = useParams();
  usePageTitle("Order");
  const { can } = useAuth();
  const q = useGet<OrderDetail>(["order", id], `/orders/${id}`);
  const staff = useGet<Employee[]>(["employees"], "/tenants/me/employees", undefined, { enabled: can("employees:manage") && can("orders:assign") });
  const [target, setTarget] = useState<string | null>(null);
  const [refund, setRefund] = useState(false);
  const assign = useApiMutation((user_id: string | null) => api.patch(`/orders/${id}/assign`, { user_id }).then((r) => r.data), { invalidate: [["order", id], ["orders"]], success: "Assignment updated" });

  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data;
  const next = can("orders:update") ? (NEXT_STATUSES[o.status] ?? []) : [];
  const addr = o.shipping_address ?? {};
  const canRefund = can("orders:refund") && ["paid", "partially_refunded"].includes(o.payment_status) && ["CANCELLED", "RETURNED"].includes(o.status);

  return (
    <>
      <Link to="/dashboard/orders" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="h-4 w-4" />Orders</Link>
      <PageHeader title={o.order_number} description={`Placed ${formatDate(o.placed_at, true)}`}
        actions={<>{next.map((s) => <Button key={s} variant={s === "CANCELLED" ? "outline" : "default"} onClick={() => setTarget(s)}>{s === "CANCELLED" ? "Cancel order" : `Mark ${titleCase(s)}`}</Button>)}{canRefund && <Button variant="destructive" onClick={() => setRefund(true)}>Refund</Button>}</>} />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card>
            <CardHeader><CardTitle>Items</CardTitle></CardHeader>
            <CardContent>
              <ul className="divide-y">{o.items.map((i) => (
                <li key={i.id} className="flex justify-between gap-3 py-3 text-sm">
                  <div><p className="font-medium">{i.product_name}</p><p className="text-xs text-muted-foreground">{i.variant_name && i.variant_name !== "Default" ? `${i.variant_name} · ` : ""}{i.sku}</p></div>
                  <div className="text-right"><p>{i.quantity} × {formatMoney(i.unit_price, o.currency)}</p><p className="font-medium">{formatMoney(i.line_total, o.currency)}</p></div>
                </li>))}</ul>
              <dl className="mt-4 space-y-1 border-t pt-3 text-sm">
                <div className="flex justify-between"><dt className="text-muted-foreground">Subtotal</dt><dd>{formatMoney(o.subtotal, o.currency)}</dd></div>
                {Number(o.discount_total) > 0 && <div className="flex justify-between"><dt className="text-muted-foreground">Discount{o.coupon_code && ` (${o.coupon_code})`}</dt><dd>−{formatMoney(o.discount_total, o.currency)}</dd></div>}
                <div className="flex justify-between"><dt className="text-muted-foreground">Tax</dt><dd>{formatMoney(o.tax_total, o.currency)}</dd></div>
                <div className="flex justify-between"><dt className="text-muted-foreground">Shipping</dt><dd>{formatMoney(o.shipping_total, o.currency)}</dd></div>
                <div className="flex justify-between border-t pt-2 text-base font-semibold"><dt>Total</dt><dd>{formatMoney(o.total, o.currency)}</dd></div>
              </dl>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>History</CardTitle></CardHeader>
            <CardContent>
              <ol className="space-y-3">{[...o.history].reverse().map((h, idx) => (
                <li key={idx} className="flex gap-3 text-sm"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-primary" /><div><p><StatusBadge status={h.to_status} /> <span className="ml-1 text-xs text-muted-foreground">{formatDate(h.created_at, true)}</span></p>{h.note && <p className="mt-0.5 text-muted-foreground">{h.note}</p>}</div></li>))}</ol>
            </CardContent>
          </Card>
        </div>
        <div className="space-y-4">
          <Card><CardHeader><CardTitle>Status</CardTitle></CardHeader><CardContent className="space-y-2 text-sm">
            <div className="flex justify-between"><span className="text-muted-foreground">Order</span><StatusBadge status={o.status} /></div>
            <div className="flex justify-between"><span className="text-muted-foreground">Payment</span><StatusBadge status={o.payment_status} /></div>
            <div className="flex justify-between"><span className="text-muted-foreground">Method</span><span className="uppercase">{o.payment_method}</span></div>
            {o.return_reason && <p className="rounded bg-amber-50 p-2 text-amber-900">Return reason: {o.return_reason}</p>}
            {o.notes && <p className="rounded bg-muted p-2">Customer note: {o.notes}</p>}
          </CardContent></Card>
          <Card><CardHeader><CardTitle>Customer</CardTitle></CardHeader><CardContent className="text-sm">
            <p className="font-medium">{o.customer_name}</p><p className="text-muted-foreground">{o.customer_email}</p>
            {can("customers:read") && <Link className="mt-1 inline-block text-primary hover:underline" to={`/dashboard/customers/${o.customer_id}`}>View customer</Link>}
          </CardContent></Card>
          <Card><CardHeader><CardTitle>Shipping address</CardTitle></CardHeader><CardContent className="text-sm text-muted-foreground">
            <p className="font-medium text-foreground">{addr.full_name}</p><p>{addr.line1}</p>{addr.line2 && <p>{addr.line2}</p>}<p>{addr.city}, {addr.state} {addr.postal_code}</p><p>{addr.country}</p>{addr.phone && <p>{addr.phone}</p>}
          </CardContent></Card>
          {o.shipment && <Card><CardHeader><CardTitle>Shipment</CardTitle></CardHeader><CardContent className="space-y-1 text-sm">
            <p><span className="text-muted-foreground">Carrier:</span> {o.shipment.carrier ?? "—"}</p><p><span className="text-muted-foreground">Tracking:</span> {o.shipment.tracking_url ? <a className="text-primary hover:underline" href={o.shipment.tracking_url} target="_blank" rel="noreferrer">{o.shipment.tracking_number ?? "Track"}</a> : o.shipment.tracking_number ?? "—"}</p>
          </CardContent></Card>}
          {can("orders:assign") && <Card><CardHeader><CardTitle>Assigned to</CardTitle></CardHeader><CardContent>
            {staff.data ? (
              <NativeSelect value={o.assigned_to_id ?? ""} onChange={(e) => assign.mutate(e.target.value || null)} aria-label="Assign order">
                <option value="">Unassigned</option>{staff.data.filter((s) => s.is_active).map((s) => <option key={s.user_id} value={s.user_id}>{s.full_name} ({s.role})</option>)}
              </NativeSelect>
            ) : <p className="text-sm text-muted-foreground">{o.assigned_to_id ? "Assigned" : "Unassigned"}</p>}
          </CardContent></Card>}
        </div>
      </div>
      {target && <StatusDialog order={o} target={target} onClose={() => setTarget(null)} />}
      {refund && <RefundDialog order={o} onClose={() => setRefund(false)} />}
    </>
  );
}
