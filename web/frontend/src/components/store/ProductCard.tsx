import { useQueryClient } from "@tanstack/react-query";
import { Heart, Package, Star } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { useWishlistIds } from "@/hooks/useWishlist";
import { api, getErrorMessage } from "@/services/api";
import { formatMoney } from "@/lib/utils";
import type { Product } from "@/types";
import { cn } from "@/utils/cn";

export function ProductCard({ product }: { product: Product }) {
  const { base, store, layout } = useStore();
  const { session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const qc = useQueryClient();
  const wished = useWishlistIds();
  const isWished = wished.has(product.id);
  const discounted = Number(product.discount_percent) > 0;

  const toggle = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (session?.role !== "customer") { navigate(`${base}/login`, { state: { from: location.pathname + location.search } }); return; }
    try {
      if (isWished) await api.delete(`/wishlist/${product.id}`); else await api.post(`/wishlist/${product.id}`);
      await qc.invalidateQueries({ queryKey: ["wishlist"] });
    } catch (err) { toast.error(getErrorMessage(err)); }
  };

  const L = layout;
  const wrap = {
    classic: "rounded-2xl border bg-card shadow-soft card-hover",
    boutique: "bg-transparent",
    tech: "rounded-lg border bg-card hover:border-primary/60 hover:shadow-glow transition-all duration-300",
    fresh: "rounded-3xl border bg-card shadow-soft card-hover",
    home: "bg-card border border-transparent hover:border-border hover:shadow-soft transition-all duration-300",
  }[L];
  const ratio = L === "boutique" ? "aspect-[3/4]" : L === "home" ? "aspect-[4/5]" : "aspect-square";
  const badge = L === "fresh" ? "rounded-full bg-primary px-2.5 py-1" : L === "boutique" ? "bg-foreground px-2 py-1 uppercase tracking-wider" : "rounded-md bg-destructive px-2 py-1";
  return (
    <Link to={`${base}/products/${product.slug}`} className={cn("group flex flex-col overflow-hidden", wrap)}>
      <div className={cn("relative overflow-hidden bg-muted", ratio, L === "fresh" && "m-2 rounded-2xl", L === "classic" && "rounded-t-2xl")}>
        {product.images[0] ? <img src={product.images[0].url} alt={product.images[0].alt ?? product.name} loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.06]" />
          : <div className="flex h-full items-center justify-center"><Package className="h-10 w-10 text-muted-foreground" /></div>}
        {discounted && <span className={cn("absolute left-2.5 top-2.5 text-[11px] font-bold text-white", badge)}>-{Number(product.discount_percent)}%</span>}
        {!product.in_stock && <span className="absolute bottom-2.5 left-2.5 rounded bg-black/75 px-2 py-0.5 text-xs text-white">Out of stock</span>}
        <button type="button" onClick={toggle} aria-label={isWished ? "Remove from wishlist" : "Add to wishlist"} aria-pressed={isWished} className="absolute right-2.5 top-2.5 rounded-full bg-white/95 p-2 shadow-md transition-transform hover:scale-110">
          <Heart className={cn("h-4 w-4", isWished ? "fill-destructive text-destructive" : "text-slate-900")} />
        </button>
      </div>
      <div className={cn("flex flex-1 flex-col gap-1 p-3.5", L === "boutique" && "px-0 text-center", L === "home" && "p-4")}>
        {product.category_name && <p className={cn("text-xs text-muted-foreground", L === "boutique" && "uppercase tracking-[0.18em]")}>{product.category_name}</p>}
        <h3 className={cn("line-clamp-2 text-sm font-semibold leading-snug", L === "boutique" && "text-base font-medium")}>{product.name}</h3>
        {product.rating_count > 0 && <p className={cn("flex items-center gap-1 text-xs text-muted-foreground", L === "boutique" && "justify-center")}><Star className="h-3 w-3 fill-amber-400 text-amber-400" />{Number(product.rating_avg).toFixed(1)} ({product.rating_count})</p>}
        <p className="mt-auto pt-1.5"><span className={cn("text-base font-bold", L === "tech" && "text-primary")}>{formatMoney(product.effective_price, store?.currency)}</span>{discounted && <span className="ml-2 text-xs text-muted-foreground line-through">{formatMoney(product.price, store?.currency)}</span>}</p>
      </div>
    </Link>
  );
}
