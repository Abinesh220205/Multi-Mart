import { ChevronDown } from "lucide-react";
import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useStore } from "@/context/StoreContext";
import { useGet } from "@/hooks/useApi";
import { buildTree } from "@/lib/categories";
import type { Category } from "@/types";
import { cn } from "@/utils/cn";

export function useCategoryTree() {
  const { slug } = useStore();
  const q = useGet<Category[]>(["store", slug, "categories"], "/categories");
  const tree = useMemo(() => buildTree((q.data ?? []).filter((c) => c.is_active)), [q.data]);
  return { tree, isLoading: q.isLoading };
}

/** Desktop category navigation with a hover / keyboard-focus dropdown for sub-categories. */
export function CategoryMenu({ className, linkClassName }: { className?: string; linkClassName?: string }) {
  const { base } = useStore();
  const { tree } = useCategoryTree();
  if (!tree.length) return null;
  const href = (slug: string) => `${base}/products?category=${slug}`;
  return (
    <ul className={cn("flex flex-wrap items-center gap-x-1", className)}>
      {tree.map((n) => (
        <li key={n.id} className="group relative">
          <Link to={href(n.slug)} className={cn("inline-flex items-center gap-1 rounded-md px-3 py-2 text-sm font-medium transition-colors hover:text-primary", linkClassName)}>
            {n.name}{n.children.length > 0 && <ChevronDown className="h-3.5 w-3.5 opacity-60 transition-transform group-hover:rotate-180" />}
          </Link>
          {n.children.length > 0 && (
            <div className="invisible absolute left-0 top-full z-40 w-64 translate-y-1 rounded-xl border bg-popover p-2 text-popover-foreground opacity-0 shadow-lift transition-all duration-150 group-focus-within:visible group-focus-within:translate-y-0 group-focus-within:opacity-100 group-hover:visible group-hover:translate-y-0 group-hover:opacity-100">
              {n.children.map((c) => (
                <div key={c.id}>
                  <Link to={href(c.slug)} className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm hover:bg-accent">
                    {c.image_url ? <img src={c.image_url} alt="" loading="lazy" className="h-8 w-8 rounded-md object-cover" /> : <span className="h-8 w-8 rounded-md bg-muted" />}
                    <span className="flex-1">{c.name}</span><span className="text-xs text-muted-foreground">{c.total}</span>
                  </Link>
                  {c.children.map((g) => <Link key={g.id} to={href(g.slug)} className="block rounded-lg py-1.5 pl-14 pr-3 text-xs text-muted-foreground hover:bg-accent hover:text-foreground">{g.name}</Link>)}
                </div>
              ))}
              <Link to={href(n.slug)} className="mt-1 block rounded-lg px-3 py-2 text-xs font-semibold text-primary hover:bg-accent">View all {n.name} →</Link>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
