import { ArrowRight, RotateCcw, ShieldCheck, Sparkles, Truck } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useCategoryTree } from "@/components/store/CategoryMenu";
import { ProductCard } from "@/components/store/ProductCard";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useStore } from "@/context/StoreContext";
import { usePageTitle, usePaged } from "@/hooks/useApi";
import type { CategoryNode } from "@/lib/categories";
import { formatMoney } from "@/lib/utils";
import type { Product } from "@/types";
import { cn } from "@/utils/cn";

function Grid({ products, loading }: { products?: Product[]; loading: boolean }) {
  if (loading) return <div className="grid grid-cols-2 gap-4 md:grid-cols-4 md:gap-6">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="aspect-[3/4]" />)}</div>;
  if (!products?.length) return <p className="text-sm text-muted-foreground">Nothing to show yet.</p>;
  return <div className="grid grid-cols-2 gap-4 md:grid-cols-4 md:gap-6">{products.map((p) => <ProductCard key={p.id} product={p} />)}</div>;
}

function SectionTitle({ title, kicker, to, toLabel = "View all" }: { title: string; kicker?: string; to?: string; toLabel?: string }) {
  return (
    <div className="mb-6 flex items-end justify-between gap-4">
      <div>{kicker && <p className="mb-1 text-xs font-semibold uppercase tracking-[0.2em] text-primary">{kicker}</p>}<h2 className="text-2xl font-bold md:text-3xl">{title}</h2></div>
      {to && <Link to={to} className="group inline-flex items-center gap-1 text-sm font-semibold text-primary">{toLabel}<ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" /></Link>}
    </div>
  );
}

function Hero() {
  const { store, base, layout } = useStore();
  const sf = store?.storefront ?? {};
  const banner = sf.banner_url || sf.hero_image;
  const title = sf.hero_title || store?.name;
  const cta = (cls?: string) => <Button size="lg" className={cls} asChild><Link to={`${base}/products`}>Shop now<ArrowRight className="h-4 w-4" /></Link></Button>;

  if (layout === "boutique") {
    return (
      <section className="relative isolate flex min-h-[520px] items-center justify-center overflow-hidden bg-neutral-900 text-white md:min-h-[640px]">
        {banner ? <img src={banner} alt="" className="absolute inset-0 -z-10 h-full w-full object-cover opacity-80" /> : <div className="absolute inset-0 -z-10 bg-gradient-to-br from-neutral-900 via-neutral-800 to-primary/60" />}
        <div className="absolute inset-0 -z-10 bg-gradient-to-t from-black/60 via-black/10 to-black/30" />
        <div className="reveal px-4 text-center">
          <p className="mb-4 text-xs font-medium uppercase tracking-[0.4em] text-white/80">New collection</p>
          <h1 className="mx-auto max-w-3xl text-4xl md:text-7xl">{title}</h1>
          {sf.hero_subtitle && <p className="mx-auto mt-5 max-w-xl text-lg text-white/85">{sf.hero_subtitle}</p>}
          <Link to={`${base}/products`} className="mt-9 inline-block border border-white px-9 py-3 text-xs font-semibold uppercase tracking-[0.3em] transition-colors hover:bg-white hover:text-black">Shop the collection</Link>
        </div>
      </section>
    );
  }
  if (layout === "tech") {
    return (
      <section className="tech-grid relative overflow-hidden border-b">
        <div className="pointer-events-none absolute -left-24 top-0 h-96 w-96 rounded-full bg-primary/30 blur-[110px]" aria-hidden />
        <div className="pointer-events-none absolute -right-20 bottom-0 h-80 w-80 rounded-full bg-fuchsia-500/20 blur-[110px]" aria-hidden />
        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-16 md:grid-cols-2 md:py-24">
          <div className="reveal">
            <span className="inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-3 py-1 text-xs font-semibold text-primary"><Sparkles className="h-3.5 w-3.5" />New arrivals every week</span>
            <h1 className="mt-5 text-4xl font-bold leading-[1.05] md:text-6xl">{title}</h1>
            {sf.hero_subtitle && <p className="mt-4 max-w-lg text-lg text-muted-foreground">{sf.hero_subtitle}</p>}
            <div className="mt-8 flex flex-wrap gap-3">{cta("shadow-glow")}<Button size="lg" variant="outline" asChild><Link to={`${base}/products?sort=rating`}>Top rated</Link></Button></div>
          </div>
          <div className="relative">
            <div className="absolute -inset-1 rounded-2xl bg-gradient-to-br from-primary to-fuchsia-500 opacity-60 blur-xl" aria-hidden />
            <div className="relative aspect-[4/3] overflow-hidden rounded-2xl border border-white/10 bg-card">
              {banner ? <img src={banner} alt="" className="h-full w-full object-cover" /> : <div className="flex h-full items-center justify-center bg-gradient-to-br from-primary/40 to-card text-6xl font-bold">{store?.name?.[0]}</div>}
            </div>
          </div>
        </div>
      </section>
    );
  }
  if (layout === "fresh") {
    return (
      <section className="mx-auto max-w-7xl px-4 pt-6">
        <div className="relative isolate overflow-hidden rounded-[2rem] bg-primary text-primary-foreground">
          {banner && <img src={banner} alt="" className="absolute inset-0 -z-10 h-full w-full object-cover opacity-40 mix-blend-overlay" />}
          <div className="absolute -right-10 -top-10 -z-10 h-72 w-72 rounded-full bg-white/15 blur-2xl" aria-hidden />
          <div className="reveal px-6 py-14 md:px-14 md:py-20">
            <span className="rounded-full bg-white/20 px-3 py-1 text-xs font-bold uppercase tracking-wider">Fresh · Daily · Local</span>
            <h1 className="mt-4 max-w-2xl text-4xl font-extrabold leading-tight md:text-6xl">{title}</h1>
            {sf.hero_subtitle && <p className="mt-3 max-w-xl text-lg opacity-90">{sf.hero_subtitle}</p>}
            <Button size="lg" variant="secondary" className="mt-8 rounded-full text-foreground" asChild><Link to={`${base}/products`}>Start shopping<ArrowRight className="h-4 w-4" /></Link></Button>
          </div>
        </div>
      </section>
    );
  }
  if (layout === "home") {
    return (
      <section className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-14 md:grid-cols-[1fr_1.1fr] md:py-20">
        <div className="reveal">
          <p className="mb-4 text-xs font-semibold uppercase tracking-[0.3em] text-primary">Crafted for living</p>
          <h1 className="text-4xl leading-[1.1] md:text-6xl">{title}</h1>
          {sf.hero_subtitle && <p className="mt-5 max-w-md text-lg text-muted-foreground">{sf.hero_subtitle}</p>}
          <div className="mt-8 flex gap-3">{cta("rounded-sm")}<Button size="lg" variant="outline" className="rounded-sm" asChild><Link to={`${base}/products?sort=rating`}>Bestsellers</Link></Button></div>
        </div>
        <div className="relative">
          <div className="aspect-[5/4] overflow-hidden rounded-t-[12rem] rounded-b-md bg-muted shadow-lift">
            {banner ? <img src={banner} alt="" className="h-full w-full object-cover" /> : <div className="h-full w-full bg-gradient-to-br from-primary/30 to-muted" />}
          </div>
        </div>
      </section>
    );
  }
  // classic
  return (
    <section className="relative overflow-hidden">
      <div className="bg-mesh absolute inset-0 opacity-50" aria-hidden />
      <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-16 md:grid-cols-2 md:py-24">
        <div className="reveal">
          <h1 className="text-4xl font-extrabold leading-tight md:text-6xl">{title}</h1>
          {sf.hero_subtitle && <p className="mt-4 max-w-lg text-lg text-muted-foreground">{sf.hero_subtitle}</p>}
          <div className="mt-8">{cta()}</div>
        </div>
        <div className="aspect-[4/3] overflow-hidden rounded-3xl bg-muted shadow-lift">
          {banner ? <img src={banner} alt="" className="h-full w-full object-cover" /> : <div className="flex h-full items-center justify-center bg-gradient-to-br from-primary/30 to-primary/5 font-display text-7xl font-extrabold text-primary/60">{store?.name?.[0]}</div>}
        </div>
      </div>
    </section>
  );
}

function Perks() {
  const { store, layout } = useStore();
  const threshold = store?.free_shipping_threshold ? formatMoney(store.free_shipping_threshold, store.currency) : null;
  const items = [
    { icon: Truck, title: threshold ? `Free shipping over ${threshold}` : "Fast delivery", text: "Tracked from our door to yours" },
    { icon: ShieldCheck, title: "Secure payments", text: "Pay online or on delivery" },
    { icon: RotateCcw, title: "Easy returns", text: "Hassle-free return requests" },
  ];
  return (
    <section className={cn("border-y", layout === "tech" ? "bg-card" : "bg-muted/50")}>
      <div className="mx-auto grid max-w-7xl gap-4 px-4 py-5 sm:grid-cols-3">
        {items.map((i) => (
          <div key={i.title} className="flex items-center gap-3"><span className="flex h-11 w-11 items-center justify-center rounded-full bg-primary/10 text-primary"><i.icon className="h-5 w-5" /></span>
            <div><p className="text-sm font-semibold">{i.title}</p><p className="text-xs text-muted-foreground">{i.text}</p></div></div>
        ))}
      </div>
    </section>
  );
}

function Tile({ node, className, children }: { node: CategoryNode; className?: string; children?: ReactNode }) {
  const { base } = useStore();
  return (
    <Link to={`${base}/products?category=${node.slug}`} className={cn("group relative block overflow-hidden", className)}>
      {node.image_url ? <img src={node.image_url} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-cover transition-transform duration-700 group-hover:scale-110" />
        : <div className="absolute inset-0 bg-gradient-to-br from-primary/40 to-primary/10" />}
      <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/10 to-transparent" />
      <div className="absolute inset-x-0 bottom-0 p-5 text-white">{children ?? <><p className="font-display text-xl font-bold">{node.name}</p><p className="text-xs text-white/80">{node.total} products</p></>}</div>
    </Link>
  );
}

function Categories() {
  const { base, layout } = useStore();
  const { tree } = useCategoryTree();
  if (!tree.length) return null;
  if (layout === "fresh") {
    return (
      <section className="mx-auto max-w-7xl px-4 pt-10">
        <SectionTitle title="Shop by category" />
        <div className="flex gap-5 overflow-x-auto pb-3 [scrollbar-width:thin]">
          {tree.map((n) => (
            <Link key={n.id} to={`${base}/products?category=${n.slug}`} className="group w-28 shrink-0 text-center">
              <span className="mx-auto block h-24 w-24 overflow-hidden rounded-full border-4 border-primary/20 bg-muted shadow-soft transition-transform duration-300 group-hover:scale-105 group-hover:border-primary">
                {n.image_url ? <img src={n.image_url} alt="" loading="lazy" className="h-full w-full object-cover" /> : <span className="flex h-full w-full items-center justify-center font-display text-2xl font-bold text-primary">{n.name[0]}</span>}
              </span>
              <span className="mt-2 block text-sm font-semibold leading-tight">{n.name}</span>
            </Link>
          ))}
        </div>
      </section>
    );
  }
  const roots = tree.slice(0, layout === "boutique" ? 3 : 4);
  const shape = { classic: "aspect-[4/3] rounded-2xl", boutique: "aspect-[3/4]", tech: "aspect-[4/3] rounded-lg border", fresh: "", home: "aspect-[4/5] rounded-sm" }[layout];
  return (
    <section className="mx-auto max-w-7xl px-4 pt-12">
      <SectionTitle kicker={layout === "boutique" ? "Collections" : "Browse"} title="Shop by category" to={`${base}/products`} toLabel="All products" />
      <div className={cn("grid gap-4 md:gap-6", layout === "boutique" ? "sm:grid-cols-3" : "grid-cols-2 lg:grid-cols-4")}>
        {roots.map((n) => (
          <div key={n.id}>
            <Tile node={n} className={shape} />
            {n.children.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {n.children.slice(0, 3).map((c) => <Link key={c.id} to={`${base}/products?category=${c.slug}`} className="flex items-center gap-1.5 rounded-full border bg-card px-2.5 py-1 text-xs hover:border-primary hover:text-primary">
                  {c.image_url && <img src={c.image_url} alt="" loading="lazy" className="h-4 w-4 rounded-full object-cover" />}{c.name}</Link>)}
              </div>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

export default function StoreHomePage() {
  const { store, base, slug } = useStore();
  usePageTitle(store?.name ?? "Store");
  const featured = usePaged<Product>(["store", slug, "featured"], "/products", { featured: true, page_size: 8 });
  const latest = usePaged<Product>(["store", slug, "latest"], "/products", { sort: "newest", page_size: 8 });
  return (
    <>
      <Hero />
      <Perks />
      <Categories />
      <div className="mx-auto max-w-7xl space-y-16 px-4 pt-14">
        {(featured.isLoading || !!featured.data?.items.length) && <section><SectionTitle kicker="Hand-picked" title="Featured" /><Grid products={featured.data?.items} loading={featured.isLoading} /></section>}
        <section><SectionTitle kicker="Just in" title="New arrivals" to={`${base}/products`} /><Grid products={latest.data?.items} loading={latest.isLoading} /></section>
      </div>
    </>
  );
}
