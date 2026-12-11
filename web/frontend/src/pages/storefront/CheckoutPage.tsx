import { useQueryClient } from "@tanstack/react-query";
import { Banknote, CreditCard, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { EmptyState, ErrorState, FullPageSpinner } from "@/components/common/feedback";
import { AddressForm, type AddressValues } from "@/components/store/AddressForm";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { useCart } from "@/hooks/useCart";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { startOnlinePayment, newKey } from "@/lib/payment";
import { api, getErrorMessage } from "@/services/api";
import type { Address, OrderDetail } from "@/types";
import { cn } from "@/utils/cn";
import { OrderSummaryBox } from "./CartPage";


export default function CheckoutPage() {
  usePageTitle("Checkout");
  const { base, store } = useStore();
  const { session } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const cartQ = useCart();
  const addrQ = useGet<Address[]>(["addresses"], "/customers/me/addresses");
  const [addressId, setAddressId] = useState<string>("");
  const [adding, setAdding] = useState(false);
  const [method, setMethod] = useState<"razorpay" | "cod" | "">("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const idemKey = useRef(newKey()); // a double-click or retry reuses the same order

  const methods = (store?.payment_methods ?? []) as ("razorpay" | "cod")[];
  useEffect(() => { if (!method && methods.length) setMethod(methods[0]); }, [methods, method]);
  useEffect(() => { if (!addressId && addrQ.data?.length) setAddressId((addrQ.data.find((a) => a.is_default) ?? addrQ.data[0]).id); }, [addrQ.data, addressId]);

  const addAddress = useApiMutation((v: AddressValues) => api.post<Address>("/customers/me/addresses", v).then((r) => r.data), { invalidate: [["addresses"]], success: "Address saved", onSuccess: (a) => { setAddressId(a.id); setAdding(false); } });
  const confirmed = useRef(false);

  const finish = async (order: OrderDetail) => {
    confirmed.current = true;
    await qc.invalidateQueries({ queryKey: ["cart"] });
    navigate(`${base}/order-success/${order.id}`, { replace: true });
  };

  const payOnline = (order: OrderDetail) => startOnlinePayment({ order, store, user: session?.user, onPaid: finish, onAbandoned: () => navigate(`${base}/account/orders/${order.id}`, { replace: true }) });

  const place = async () => {
    if (!addressId || !method) return;
    setBusy(true);
    try {
      const { data: order } = await api.post<OrderDetail>("/orders", { address_id: addressId, payment_method: method, notes: notes || null }, { headers: { "Idempotency-Key": idemKey.current } });
      if (method === "cod") await finish(order); else await payOnline(order);
    } catch (e) {
      toast.error(getErrorMessage(e));
      void qc.invalidateQueries({ queryKey: ["cart"] });
    } finally { setBusy(false); }
  };

  const cart = cartQ.data;
  if (cartQ.isLoading || addrQ.isLoading) return <FullPageSpinner />;
  if (cartQ.isError || !cart) return <ErrorState error={cartQ.error} onRetry={() => cartQ.refetch()} />;
  if (cart.items.length === 0 && !confirmed.current) return <Navigate to={`${base}/cart`} replace />;
  const noMethods = methods.length === 0;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="mb-6 text-2xl font-bold">Checkout</h1>
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-8">
          <section>
            <div className="mb-3 flex items-center justify-between"><h2 className="font-semibold">1. Shipping address</h2>{!adding && <Button variant="outline" size="sm" onClick={() => setAdding(true)}><Plus className="h-4 w-4" />New address</Button>}</div>
            {adding ? <div className="rounded-lg border p-4"><AddressForm onSubmit={(v) => addAddress.mutate(v)} loading={addAddress.isPending} onCancel={addrQ.data?.length ? () => setAdding(false) : undefined} /></div>
              : !addrQ.data?.length ? <EmptyState title="Add a delivery address" action={<Button onClick={() => setAdding(true)}>Add address</Button>} />
              : <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Shipping address">
                  {addrQ.data.map((a) => (
                    <label key={a.id} className={cn("cursor-pointer rounded-lg border p-3 text-sm", addressId === a.id && "border-primary ring-1 ring-primary")}>
                      <input type="radio" name="address" className="sr-only" checked={addressId === a.id} onChange={() => setAddressId(a.id)} />
                      <p className="font-medium">{a.full_name}{a.label && <span className="ml-2 text-xs font-normal text-muted-foreground">{a.label}</span>}</p>
                      <p className="text-muted-foreground">{a.line1}{a.line2 ? `, ${a.line2}` : ""}</p><p className="text-muted-foreground">{a.city}, {a.state} {a.postal_code}</p><p className="text-muted-foreground">{a.phone}</p>
                    </label>))}
                </div>}
          </section>
          <section>
            <h2 className="mb-3 font-semibold">2. Payment</h2>
            {noMethods ? <p className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">This store has no payment method enabled right now.</p> : (
              <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Payment method">
                {methods.includes("razorpay") && <label className={cn("flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm", method === "razorpay" && "border-primary ring-1 ring-primary")}><input type="radio" name="pm" className="sr-only" checked={method === "razorpay"} onChange={() => setMethod("razorpay")} /><CreditCard className="h-5 w-5 text-primary" /><span><b>Pay online</b><br /><span className="text-muted-foreground">Cards, UPI, netbanking</span></span></label>}
                {methods.includes("cod") && <label className={cn("flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm", method === "cod" && "border-primary ring-1 ring-primary")}><input type="radio" name="pm" className="sr-only" checked={method === "cod"} onChange={() => setMethod("cod")} /><Banknote className="h-5 w-5 text-primary" /><span><b>Cash on delivery</b><br /><span className="text-muted-foreground">Pay when it arrives</span></span></label>}
              </div>)}
          </section>
          <section><h2 className="mb-3 font-semibold">3. Notes (optional)</h2><Textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} placeholder="Delivery instructions…" /></section>
        </div>
        <OrderSummaryBox cart={cart}>
          <Button className="w-full" size="lg" disabled={!addressId || !method || cart.has_issues} loading={busy} onClick={place}>{method === "cod" ? "Place order" : "Pay & place order"}</Button>
          {cart.has_issues && <p className="text-xs text-destructive">Fix the items in your cart first. <Link className="underline" to={`${base}/cart`}>Back to cart</Link></p>}
          <p className="text-xs text-muted-foreground">Prices, tax and shipping are calculated by the store when you place the order.</p>
        </OrderSummaryBox>
      </div>
    </div>
  );
}
