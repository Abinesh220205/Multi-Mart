import { Minus, Plus, ShoppingCart, Tag, Trash2, X } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { EmptyState, ErrorState, FullPageSpinner } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { useCart } from "@/hooks/useCart";
import { useApiMutation, usePageTitle } from "@/hooks/useApi";
import { formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { Cart } from "@/types";

export function OrderSummaryBox({ cart, children }: { cart: Cart; children?: React.ReactNode }) {
  const c = cart.currency;
  const row = (label: string, v: string, cls = "") => <div className={`flex justify-between text-sm ${cls}`}><dt className="text-muted-foreground">{label}</dt><dd>{v}</dd></div>;
  return (
    <aside className="h-fit space-y-3 rounded-lg border p-5">
      <h2 className="font-semibold">Order summary</h2>
      <dl className="space-y-2">
        {row(`Subtotal (${cart.item_count} item${cart.item_count === 1 ? "" : "s"})`, formatMoney(cart.subtotal, c))}
        {Number(cart.discount) > 0 && row(`Discount${cart.coupon_code ? ` (${cart.coupon_code})` : ""}`, `−${formatMoney(cart.discount, c)}`, "text-emerald-700")}
        {row("Tax", formatMoney(cart.tax, c))}
        {row("Shipping", Number(cart.shipping) === 0 ? "Free" : formatMoney(cart.shipping, c))}
        <div className="flex justify-between border-t pt-3 text-base font-semibold"><dt>Total</dt><dd>{formatMoney(cart.total, c)}</dd></div>
      </dl>
      {children}
    </aside>
  );
}

export default function CartPage() {
  usePageTitle("Your cart");
  const { base } = useStore();
  const { session } = useAuth();
  const navigate = useNavigate();
  const q = useCart();
  const [code, setCode] = useState("");
  const inv = [["cart"]];
  const update = useApiMutation((v: { id: string; quantity: number }) => api.patch(`/cart/items/${v.id}`, { quantity: v.quantity }).then((r) => r.data), { invalidate: inv });
  const remove = useApiMutation((id: string) => api.delete(`/cart/items/${id}`).then((r) => r.data), { invalidate: inv });
  const clear = useApiMutation(() => api.delete("/cart").then((r) => r.data), { invalidate: inv });
  const apply = useApiMutation(() => api.post("/cart/coupon", { code: code.trim() }).then((r) => r.data), { invalidate: inv, success: "Coupon applied", onSuccess: () => setCode("") });
  const unapply = useApiMutation(() => api.delete("/cart/coupon").then((r) => r.data), { invalidate: inv });

  if (session?.role !== "customer") return <div className="mx-auto max-w-3xl px-4 py-10"><EmptyState icon={ShoppingCart} title="Sign in to see your cart" description="Your cart is saved to your account." action={<Button asChild><Link to={`${base}/login`} state={{ from: `${base}/cart` }}>Sign in</Link></Button>} /></div>;
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const cart = q.data;
  if (cart.items.length === 0) return <div className="mx-auto max-w-3xl px-4 py-10"><EmptyState icon={ShoppingCart} title="Your cart is empty" action={<Button asChild><Link to={`${base}/products`}>Continue shopping</Link></Button>} /></div>;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="mb-4 flex items-center justify-between"><h1 className="text-2xl font-bold">Shopping cart</h1><Button variant="ghost" size="sm" onClick={() => clear.mutate()} loading={clear.isPending}>Clear cart</Button></div>
      {cart.has_issues && <div role="alert" className="mb-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">Some items need attention before you can check out.</div>}
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <ul className="divide-y rounded-lg border">
          {cart.items.map((i) => (
            <li key={i.id} className="flex gap-4 p-4">
              {i.image_url ? <img src={i.image_url} alt="" className="h-20 w-20 shrink-0 rounded object-cover" /> : <div className="h-20 w-20 shrink-0 rounded bg-muted" />}
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <Link to={`${base}/products/${i.product_slug}`} className="font-medium hover:underline">{i.product_name}</Link>
                {i.variant_name && i.variant_name !== "Default" && <p className="text-xs text-muted-foreground">{i.variant_name}</p>}
                <p className="text-sm">{formatMoney(i.unit_price, cart.currency)}{i.unit_price !== i.original_price && <span className="ml-2 text-xs text-muted-foreground line-through">{formatMoney(i.original_price, cart.currency)}</span>}</p>
                {i.issue && <p className="text-xs font-medium text-destructive">{i.issue}</p>}
                <div className="mt-auto flex items-center gap-3">
                  <div className="inline-flex items-center rounded-md border">
                    <Button variant="ghost" size="icon" className="h-8 w-8" aria-label="Decrease quantity" disabled={i.quantity <= 1 || update.isPending} onClick={() => update.mutate({ id: i.id, quantity: i.quantity - 1 })}><Minus className="h-3 w-3" /></Button>
                    <span className="w-8 text-center text-sm">{i.quantity}</span>
                    <Button variant="ghost" size="icon" className="h-8 w-8" aria-label="Increase quantity" disabled={i.quantity >= Math.min(i.available_stock, 100) || update.isPending} onClick={() => update.mutate({ id: i.id, quantity: i.quantity + 1 })}><Plus className="h-3 w-3" /></Button>
                  </div>
                  <button className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-destructive" onClick={() => remove.mutate(i.id)}><Trash2 className="h-3 w-3" />Remove</button>
                </div>
              </div>
              <p className="font-semibold">{formatMoney(i.line_total, cart.currency)}</p>
            </li>
          ))}
        </ul>
        <OrderSummaryBox cart={cart}>
          <div className="space-y-1">
            {cart.coupon_code ? (
              <div className="flex items-center justify-between rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800"><span className="inline-flex items-center gap-1"><Tag className="h-4 w-4" />{cart.coupon_code}</span><button aria-label="Remove coupon" onClick={() => unapply.mutate()}><X className="h-4 w-4" /></button></div>
            ) : (
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (code.trim()) apply.mutate(); }}><Input value={code} onChange={(e) => setCode(e.target.value)} placeholder="Coupon code" aria-label="Coupon code" className="uppercase" /><Button type="submit" variant="outline" loading={apply.isPending}>Apply</Button></form>
            )}
            {cart.coupon_error && <p className="text-xs text-destructive">{cart.coupon_error}</p>}
          </div>
          <Button className="w-full" size="lg" disabled={cart.has_issues} onClick={() => navigate(`${base}/checkout`)}>Proceed to checkout</Button>
        </OrderSummaryBox>
      </div>
    </div>
  );
}
