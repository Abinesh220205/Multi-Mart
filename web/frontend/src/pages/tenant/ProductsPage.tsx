import { Package, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { SearchBar } from "@/components/common/SearchBar";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/form-field";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useDebounced, useGet, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { Category, Product } from "@/types";

export default function ProductsPage() {
  usePageTitle("Products");
  const { can } = useAuth();
  const navigate = useNavigate();
  const canWrite = can("products:write");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [toDelete, setToDelete] = useState<Product | null>(null);
  const dq = useDebounced(q);
  const query = usePaged<Product>(["products"], "/products", { q: dq, status, category_id: category, page, page_size: 15 });
  const cats = useGet<Category[]>(["categories", "all"], "/categories");
  const del = useApiMutation((id: string) => api.delete(`/products/${id}`).then((r) => r.data), { invalidate: [["products"], ["subscription"]], success: "Product deleted", onSuccess: () => setToDelete(null) });

  return (
    <>
      <PageHeader title="Products" description="Everything you sell" actions={canWrite && <Button asChild><Link to="/dashboard/products/new"><Plus className="h-4 w-4" />Add product</Link></Button>} />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <SearchBar value={q} onChange={(v) => { setQ(v); setPage(1); }} placeholder="Search name, SKU…" />
        <NativeSelect className="sm:w-40" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option><option value="active">Active</option><option value="draft">Draft</option><option value="archived">Archived</option></NativeSelect>
        <NativeSelect className="sm:w-48" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} aria-label="Category"><option value="">All categories</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</NativeSelect>
      </div>
      <DataTable query={query} rowKey={(p) => p.id} onPage={setPage} emptyIcon={Package} emptyTitle="No products found" emptyDescription={canWrite ? "Add your first product to start selling." : undefined}
        onRowClick={(p) => navigate(`/dashboard/products/${p.id}`)}
        columns={[
          { header: "Product", cell: (p) => (
            <div className="flex items-center gap-3">
              {p.images[0] ? <img src={p.images[0].url} alt="" className="h-10 w-10 rounded object-cover" /> : <div className="flex h-10 w-10 items-center justify-center rounded bg-muted"><Package className="h-4 w-4 text-muted-foreground" /></div>}
              <div className="min-w-0"><p className="truncate font-medium">{p.name}</p><p className="text-xs text-muted-foreground">{p.sku}</p></div>
            </div>) },
          { header: "Category", hideOnMobile: true, cell: (p) => p.category_name ?? "—" },
          { header: "Price", cell: (p) => <div><span className="font-medium">{formatMoney(p.effective_price)}</span>{Number(p.discount_percent) > 0 && <span className="ml-1 text-xs text-muted-foreground line-through">{formatMoney(p.price)}</span>}</div> },
          { header: "Stock", hideOnMobile: true, cell: (p) => <span className={p.available_stock === 0 ? "font-medium text-destructive" : ""}>{p.available_stock}</span> },
          { header: "Status", cell: (p) => <StatusBadge status={p.status} /> },
          { header: "", className: "text-right", cell: (p) => canWrite ? <Button size="icon" variant="ghost" aria-label={`Delete ${p.name}`} onClick={(e) => { e.stopPropagation(); setToDelete(p); }}><Trash2 className="h-4 w-4 text-destructive" /></Button> : null },
        ]} />
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={`Delete ${toDelete?.name}?`} description="The product disappears from your store. Past orders keep their history." confirmLabel="Delete" destructive loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete.id)} />
    </>
  );
}
