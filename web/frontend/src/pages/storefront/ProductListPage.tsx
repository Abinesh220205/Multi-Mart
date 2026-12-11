import { PackageSearch } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { EmptyState, ErrorState } from "@/components/common/feedback";
import { ProductCard } from "@/components/store/ProductCard";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { useStore } from "@/context/StoreContext";
import { useGet, useDebounced, usePageTitle, usePaged } from "@/hooks/useApi";
import { useEffect, useMemo, useState } from "react";
import { buildTree, flattenTree } from "@/lib/categories";
import type { Category, Product } from "@/types";

export default function ProductListPage() {
  const { slug } = useStore();
  usePageTitle("Shop");
  const [sp, setSp] = useSearchParams();
  const get = (k: string) => sp.get(k) ?? "";
  const set = (patch: Record<string, string>) => {
    const next = new URLSearchParams(sp);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    if (!("page" in patch)) next.delete("page");
    setSp(next, { replace: true });
  };
  const page = Number(get("page")) || 1;
  const [q, setQ] = useState(get("q"));
  const dq = useDebounced(q, 350);
  useEffect(() => { if (dq !== get("q")) set({ q: dq }); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [dq]);
  useEffect(() => { setQ(get("q")); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [sp.get("q")]);
  const [minP, setMinP] = useState(get("min_price"));
  const [maxP, setMaxP] = useState(get("max_price"));

  const cats = useGet<Category[]>(["store", slug, "categories"], "/categories");
  const query = usePaged<Product>(["store", slug, "products"], "/products", {
    q: get("q"), category_slug: get("category"), min_price: get("min_price"), max_price: get("max_price"),
    in_stock: get("in_stock") ? true : undefined, sort: get("sort") || "newest", page, page_size: 12,
  });

  const tree = useMemo(() => buildTree((cats.data ?? []).filter((c) => c.is_active)), [cats.data]);
  const flat = useMemo(() => flattenTree(tree), [tree]);
  const selected = flat.find((f) => f.node.slug === get("category"))?.node;
  // The branch of the tree that contains the selected category stays expanded.
  const openIds = useMemo(() => {
    const ids = new Set<string>();
    let cur: (typeof tree)[number] | undefined = selected;
    while (cur) { ids.add(cur.id); cur = flat.find((f) => f.node.id === cur?.parent_id)?.node; }
    return ids;
  }, [selected, flat]);
  const renderNodes = (nodes: typeof tree, depth = 0): React.ReactNode => (
    <ul className={depth ? "mt-1 space-y-1 border-l pl-3" : "space-y-1"}>
      {nodes.map((c) => (
        <li key={c.id}>
          <button className={`flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left ${get("category") === c.slug ? "bg-primary/10 font-semibold text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground"}`} onClick={() => set({ category: c.slug })}>
            <span className="flex items-center gap-2">{c.image_url && depth === 0 && <img src={c.image_url} alt="" className="h-6 w-6 rounded object-cover" />}{c.name}</span><span className="text-xs">{c.total}</span>
          </button>
          {c.children.length > 0 && (openIds.has(c.id) || get("category") === c.slug) && renderNodes(c.children, depth + 1)}
        </li>
      ))}
    </ul>
  );

  return (
    <div className="mx-auto grid max-w-7xl gap-8 px-4 py-8 lg:grid-cols-[260px_1fr]">
      <aside className="space-y-5">
        <div><label className="mb-1 block text-sm font-medium" htmlFor="q">Search</label><Input id="q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search products" /></div>
        <div>
          <p className="mb-2 text-sm font-semibold">Categories</p>
          <button className={`mb-1 w-full rounded-md px-2 py-1.5 text-left text-sm ${!get("category") ? "bg-primary/10 font-semibold text-primary" : "text-muted-foreground hover:bg-muted"}`} onClick={() => set({ category: "" })}>All products</button>
          <div className="text-sm">{renderNodes(tree)}</div>
        </div>
        <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); set({ min_price: minP, max_price: maxP }); }}>
          <p className="text-sm font-medium">Price</p>
          <div className="flex gap-2"><Input type="number" min={0} placeholder="Min" aria-label="Minimum price" value={minP} onChange={(e) => setMinP(e.target.value)} /><Input type="number" min={0} placeholder="Max" aria-label="Maximum price" value={maxP} onChange={(e) => setMaxP(e.target.value)} /></div>
          <Button type="submit" size="sm" variant="outline" className="w-full">Apply</Button>
        </form>
        <label className="flex items-center gap-2 text-sm"><Checkbox checked={!!get("in_stock")} onCheckedChange={(c) => set({ in_stock: c ? "1" : "" })} />In stock only</label>
        {sp.toString() && <Button variant="ghost" size="sm" onClick={() => { setSp({}); setMinP(""); setMaxP(""); }}>Clear filters</Button>}
      </aside>
      <section>
        {selected && (
          <div className="relative mb-6 overflow-hidden rounded-2xl bg-gradient-to-br from-primary/20 to-primary/5">
            {selected.image_url && <img src={selected.image_url} alt="" className="absolute inset-0 h-full w-full object-cover" />}
            <div className={`relative p-6 md:p-8 ${selected.image_url ? "bg-gradient-to-r from-black/70 to-black/10 text-white" : ""}`}>
              <h1 className="text-2xl font-bold md:text-3xl">{selected.name}</h1>
              {selected.description && <p className="mt-1 max-w-xl text-sm opacity-90">{selected.description}</p>}
              {selected.children.length > 0 && <div className="mt-3 flex flex-wrap gap-2">{selected.children.map((c) => <button key={c.id} onClick={() => set({ category: c.slug })} className="rounded-full bg-white/90 px-3 py-1 text-xs font-semibold text-slate-900 hover:bg-white">{c.name}</button>)}</div>}
            </div>
          </div>
        )}
        <div className="mb-4 flex items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">{query.data ? `${query.data.total} product${query.data.total === 1 ? "" : "s"}` : " "}</p>
          <NativeSelect className="w-48" value={get("sort") || "newest"} onChange={(e) => set({ sort: e.target.value })} aria-label="Sort by">
            <option value="newest">Newest</option><option value="price_asc">Price: low to high</option><option value="price_desc">Price: high to low</option><option value="name">Name</option><option value="rating">Top rated</option>
          </NativeSelect>
        </div>
        {query.isLoading ? <div className="grid grid-cols-2 gap-4 md:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="aspect-[3/4]" />)}</div>
          : query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} />
          : !query.data?.items.length ? <EmptyState icon={PackageSearch} title="No products match your filters" description="Try removing a filter or searching for something else." />
          : <>
              <div className="grid grid-cols-2 gap-4 md:grid-cols-3">{query.data.items.map((p) => <ProductCard key={p.id} product={p} />)}</div>
              {query.data.pages > 1 && <Pagination page={query.data.page} pages={query.data.pages} total={query.data.total} onPageChange={(p) => set({ page: String(p) })} className="mt-6" />}
            </>}
      </section>
    </div>
  );
}
