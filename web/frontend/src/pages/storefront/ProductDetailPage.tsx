import { useQueryClient } from "@tanstack/react-query";
import { Heart, Minus, Package, Plus, ShoppingCart, Star } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { EmptyState, ErrorState, FullPageSpinner } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { useApiMutation, useGet, usePageTitle, usePaged } from "@/hooks/useApi";
import { useWishlistIds } from "@/hooks/useWishlist";
import { formatDate, formatMoney } from "@/lib/utils";
import { api, getErrorCode, getErrorMessage } from "@/services/api";
import type { Product, Review } from "@/types";
import { cn } from "@/utils/cn";

const Stars = ({ value }: { value: number }) => <span aria-label={`${value} out of 5`} className="inline-flex">{[1, 2, 3, 4, 5].map((i) => <Star key={i} className={cn("h-4 w-4", i <= Math.round(value) ? "fill-amber-400 text-amber-400" : "text-muted-foreground/40")} />)}</span>;

function ReviewForm({ productId, onDone }: { productId: string; onDone: () => void }) {
  const [rating, setRating] = useState(5);
  const [title, setTitle] = useState("");
  const [comment, setComment] = useState("");
  const m = useApiMutation(() => api.post(`/products/${productId}/reviews`, { rating, title: title || null, comment: comment || null }).then((r) => r.data), { success: "Thanks for your review!", onSuccess: onDone });
  return (
    <form className="space-y-3 rounded-lg border p-4" onSubmit={(e) => { e.preventDefault(); m.mutate(); }}>
      <p className="font-medium">Write a review</p>
      <div className="flex gap-1" role="radiogroup" aria-label="Rating">{[1, 2, 3, 4, 5].map((i) => <button type="button" key={i} role="radio" aria-checked={rating === i} aria-label={`${i} star${i > 1 ? "s" : ""}`} onClick={() => setRating(i)}><Star className={cn("h-6 w-6", i <= rating ? "fill-amber-400 text-amber-400" : "text-muted-foreground/40")} /></button>)}</div>
      <Field label="Title"><Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={150} /></Field>
      <Field label="Your review"><Textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
      <Button type="submit" loading={m.isPending}>Submit review</Button>
      <p className="text-xs text-muted-foreground">Only customers with a delivered order of this product can review it.</p>
    </form>
  );
}

export default function ProductDetailPage() {
  const { productSlug = "" } = useParams();
  const { base, store, slug } = useStore();
  const { session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const qc = useQueryClient();
  const q = useGet<Product>(["store", slug, "product", productSlug], `/products/slug/${productSlug}`);
  const p = q.data;
  usePageTitle(p ? `${p.name} – ${store?.name ?? ""}` : "Product");
  const [variantId, setVariantId] = useState<string>("");
  const [qty, setQty] = useState(1);
  const [imgIdx, setImgIdx] = useState(0);
  const [reviewPage, setReviewPage] = useState(1);
  const wished = useWishlistIds();
  const reviews = usePaged<Review>(["store", slug, "reviews", p?.id ?? ""], `/products/${p?.id}/reviews`, { page: reviewPage, page_size: 5 }, { enabled: !!p });

  const variant = useMemo(() => p?.variants.find((v) => v.id === variantId) ?? p?.variants.find((v) => v.is_default) ?? p?.variants[0], [p, variantId]);
  const sellable = useMemo(() => p?.variants.filter((v) => v.is_active) ?? [], [p]);
  const hasChoice = sellable.length > 1;
  const stock = variant?.available_stock ?? 0;
  const customer = session?.role === "customer";
  const requireLogin = () => navigate(`${base}/login`, { state: { from: location.pathname } });

  const add = useApiMutation(() => api.post("/cart/items", { product_id: p!.id, variant_id: variant!.id, quantity: qty }).then((r) => r.data), {
    invalidate: [["cart"]], onSuccess: () => toast.success("Added to cart", { action: { label: "View cart", onClick: () => navigate(`${base}/cart`) } }),
  });
  const toggleWish = async () => {
    if (!customer) return requireLogin();
    try { if (wished.has(p!.id)) await api.delete(`/wishlist/${p!.id}`); else await api.post(`/wishlist/${p!.id}`); await qc.invalidateQueries({ queryKey: ["wishlist"] }); } catch (e) { toast.error(getErrorMessage(e)); }
  };

  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !p) return <div className="mx-auto max-w-3xl py-10">{getErrorCode(q.error) === "product_not_found" || (q.error as { response?: { status?: number } })?.response?.status === 404 ? <EmptyState icon={Package} title="Product not found" action={<Button asChild><Link to={`${base}/products`}>Back to shop</Link></Button>} /> : <ErrorState error={q.error} onRetry={() => q.refetch()} />}</div>;

  const price = variant?.effective_price ?? p.effective_price;
  const discounted = Number(p.discount_percent) > 0;
  const images = p.images;
  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <nav className="mb-4 text-sm text-muted-foreground"><Link to={base} className="hover:underline">Home</Link> / <Link to={`${base}/products`} className="hover:underline">Shop</Link> / <span className="text-foreground">{p.name}</span></nav>
      <div className="grid gap-8 md:grid-cols-2">
        <div>
          <div className="aspect-square overflow-hidden rounded-lg border bg-muted">{images[imgIdx] ? <img src={images[imgIdx].url} alt={images[imgIdx].alt ?? p.name} className="h-full w-full object-cover" /> : <div className="flex h-full items-center justify-center"><Package className="h-16 w-16 text-muted-foreground" /></div>}</div>
          {images.length > 1 && <div className="mt-3 flex gap-2 overflow-x-auto">{images.map((im, i) => <button key={im.id} onClick={() => setImgIdx(i)} aria-label={`Image ${i + 1}`} className={cn("h-16 w-16 shrink-0 overflow-hidden rounded border-2", i === imgIdx ? "border-primary" : "border-transparent")}><img src={im.url} alt="" className="h-full w-full object-cover" /></button>)}</div>}
        </div>
        <div className="space-y-4">
          {p.category_name && <p className="text-sm text-muted-foreground">{p.category_name}</p>}
          <h1 className="text-2xl font-bold md:text-3xl">{p.name}</h1>
          {p.rating_count > 0 && <div className="flex items-center gap-2 text-sm"><Stars value={Number(p.rating_avg)} /><span className="text-muted-foreground">{Number(p.rating_avg).toFixed(1)} · {p.rating_count} review{p.rating_count === 1 ? "" : "s"}</span></div>}
          <p className="text-2xl font-semibold">{formatMoney(price, store?.currency)}{discounted && !variant?.price_override && <><span className="ml-3 text-base font-normal text-muted-foreground line-through">{formatMoney(p.price, store?.currency)}</span><span className="ml-2 rounded bg-destructive/10 px-2 py-0.5 text-sm text-destructive">{Number(p.discount_percent)}% off</span></>}</p>
          {p.description && <p className="whitespace-pre-line text-sm text-muted-foreground">{p.description}</p>}
          {hasChoice && (
            <div><p className="mb-2 text-sm font-medium">Options</p>
              <div className="flex flex-wrap gap-2">{sellable.map((v) => <button key={v.id} type="button" disabled={v.available_stock === 0} onClick={() => { setVariantId(v.id); setQty(1); }} className={cn("rounded-md border px-3 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-40 disabled:line-through", v.id === variant?.id ? "border-primary bg-primary/10 text-primary" : "hover:border-primary")}>{v.name}</button>)}</div></div>
          )}
          <p className={cn("text-sm", stock === 0 ? "font-medium text-destructive" : stock <= 5 ? "text-amber-700" : "text-emerald-700")}>{stock === 0 ? "Out of stock" : stock <= 5 ? `Only ${stock} left` : "In stock"}</p>
          <div className="flex flex-wrap items-center gap-3">
            <div className="inline-flex items-center rounded-md border">
              <Button type="button" variant="ghost" size="icon" aria-label="Decrease quantity" disabled={qty <= 1} onClick={() => setQty((n) => n - 1)}><Minus className="h-4 w-4" /></Button>
              <span className="w-10 text-center text-sm" aria-live="polite">{qty}</span>
              <Button type="button" variant="ghost" size="icon" aria-label="Increase quantity" disabled={qty >= Math.min(stock, 100)} onClick={() => setQty((n) => n + 1)}><Plus className="h-4 w-4" /></Button>
            </div>
            <Button size="lg" disabled={stock === 0 || !variant} loading={add.isPending} onClick={() => (customer ? add.mutate() : requireLogin())}><ShoppingCart className="h-4 w-4" />{customer ? "Add to cart" : "Sign in to buy"}</Button>
            <Button type="button" variant="outline" size="lg" onClick={toggleWish} aria-pressed={wished.has(p.id)}><Heart className={cn("h-4 w-4", wished.has(p.id) && "fill-destructive text-destructive")} />{wished.has(p.id) ? "Saved" : "Wishlist"}</Button>
          </div>
          <p className="text-xs text-muted-foreground">SKU {variant?.sku ?? p.sku}</p>
        </div>
      </div>
      <section className="mt-12 max-w-3xl space-y-4">
        <h2 className="text-xl font-bold">Customer reviews</h2>
        {reviews.isLoading ? <p className="text-sm text-muted-foreground">Loading reviews…</p> : !reviews.data?.items.length ? <p className="text-sm text-muted-foreground">No reviews yet.</p> : (
          <ul className="divide-y rounded-lg border">{reviews.data.items.map((r) => <li key={r.id} className="space-y-1 p-4 text-sm"><div className="flex items-center gap-2"><Stars value={r.rating} /><span className="font-medium">{r.title}</span></div><p className="text-muted-foreground">{r.comment}</p><p className="text-xs text-muted-foreground">{r.customer_name} · {formatDate(r.created_at)}</p></li>)}</ul>)}
        {reviews.data && reviews.data.pages > 1 && <div className="flex gap-2"><Button size="sm" variant="outline" disabled={reviewPage <= 1} onClick={() => setReviewPage((n) => n - 1)}>Previous</Button><Button size="sm" variant="outline" disabled={reviewPage >= reviews.data.pages} onClick={() => setReviewPage((n) => n + 1)}>Next</Button></div>}
        {customer && <ReviewForm productId={p.id} onDone={() => { qc.invalidateQueries({ queryKey: ["store", slug, "reviews"] }); qc.invalidateQueries({ queryKey: ["store", slug, "product"] }); }} />}
      </section>
    </div>
  );
}
