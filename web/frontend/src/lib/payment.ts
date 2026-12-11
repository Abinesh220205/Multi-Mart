import { toast } from "sonner";
import { api, getErrorMessage } from "@/services/api";
import type { OrderDetail, PaymentOrder, PublicTenant, Session } from "@/types";

declare global { interface Window { Razorpay?: new (opts: Record<string, unknown>) => { open: () => void; on: (ev: string, cb: (r: unknown) => void) => void } } }

export const newKey = (): string =>
  typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;

function loadRazorpay(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) return resolve(true);
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve(true);
    s.onerror = () => resolve(false);
    document.body.appendChild(s);
  });
}

interface PayArgs {
  order: Pick<OrderDetail, "id">;
  store?: PublicTenant;
  user?: Session["user"];
  onPaid: (order: OrderDetail) => void | Promise<void>;
  /** Called when the shopper abandons or the payment fails; the order stays payable for a while. */
  onAbandoned: () => void;
}

/** Creates (or reuses) the gateway order, opens Razorpay Checkout (or the mock gateway in dev) and verifies the result server-side. */
export async function startOnlinePayment({ order, store, user, onPaid, onAbandoned }: PayArgs): Promise<void> {
  const { data: po } = await api.post<PaymentOrder>("/payments/create-order", { order_id: order.id });
  const verify = async (r: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) => {
    try { const { data } = await api.post<OrderDetail>("/payments/verify", r); await onPaid(data); }
    catch (e) { toast.error(getErrorMessage(e)); onAbandoned(); }
  };
  if (po.mock) {
    const ok = window.confirm(`TEST PAYMENT of ${po.currency} ${(po.amount / 100).toFixed(2)} (mock gateway).\n\nOK = payment succeeds, Cancel = payment fails.`);
    const { data: sim } = await api.post("/payments/mock/pay", { provider_order_id: po.provider_order_id, fail: !ok });
    if (!ok) { toast.error("Payment failed. You can retry from My orders."); onAbandoned(); return; }
    return verify(sim);
  }
  if (!(await loadRazorpay()) || !window.Razorpay) { toast.error("Could not load the payment window. Check your connection and retry."); onAbandoned(); return; }
  const rz = new window.Razorpay({
    key: po.key_id, amount: po.amount, currency: po.currency, order_id: po.provider_order_id, name: store?.name, description: `Order ${po.order_number}`,
    prefill: { name: user?.full_name, email: user?.email, contact: user?.phone ?? undefined },
    theme: { color: store?.storefront?.theme_color ?? "#4f46e5" },
    handler: verify,
    modal: { ondismiss: () => { toast.info("Payment not completed. You can retry from My orders."); onAbandoned(); } },
  });
  rz.on("payment.failed", () => toast.error("Payment failed. You can retry."));
  rz.open();
}
