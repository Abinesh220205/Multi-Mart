import { Building2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { SearchBar } from "@/components/common/SearchBar";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { NativeSelect } from "@/components/ui/form-field";
import { useApiMutation, useDebounced, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { AdminTenant } from "@/types";

export default function AdminTenantsPage() {
  usePageTitle("Stores");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const query = usePaged<AdminTenant>(["admin", "tenants"], "/admin/tenants", { q: dq, status, page, page_size: 15 });
  const [target, setTarget] = useState<{ t: AdminTenant; status: "active" | "suspended" } | null>(null);
  const mut = useApiMutation(
    (v: { id: string; status: "active" | "suspended" }) => api.patch(`/admin/tenants/${v.id}/status`, { status: v.status }).then((r) => r.data),
    { invalidate: [["admin", "tenants"], ["admin", "analytics"]], onSuccess: () => { toast.success("Store updated"); setTarget(null); } },
  );

  return (
    <>
      <PageHeader title="Stores" description="Approve new stores and suspend misbehaving ones" />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <SearchBar value={q} onChange={(v) => { setQ(v); setPage(1); }} placeholder="Search by name or URL" />
        <NativeSelect className="sm:w-44" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status">
          <option value="">All statuses</option><option value="pending">Pending</option><option value="active">Active</option><option value="suspended">Suspended</option>
        </NativeSelect>
      </div>
      <DataTable query={query} rowKey={(t) => t.id} onPage={setPage} emptyIcon={Building2} emptyTitle="No stores found"
        columns={[
          { header: "Store", cell: (t) => <div><p className="font-medium">{t.name}</p><p className="text-xs text-muted-foreground">/store/{t.slug} · {t.email ?? "—"}</p></div> },
          { header: "Status", cell: (t) => <StatusBadge status={t.status} /> },
          { header: "Plan", hideOnMobile: true, cell: (t) => <span className="text-sm">{t.plan_code ?? "—"}</span> },
          { header: "Products", hideOnMobile: true, cell: (t) => t.product_count },
          { header: "Orders", hideOnMobile: true, cell: (t) => t.order_count },
          { header: "Revenue", hideOnMobile: true, cell: (t) => formatMoney(t.revenue) },
          { header: "Created", hideOnMobile: true, cell: (t) => formatDate(t.created_at) },
          { header: "", className: "text-right", cell: (t) => (
            <div className="flex justify-end gap-2">
              {t.status !== "active" && <Button size="sm" onClick={() => setTarget({ t, status: "active" })}>{t.status === "pending" ? "Approve" : "Reactivate"}</Button>}
              {t.status !== "suspended" && <Button size="sm" variant="outline" onClick={() => setTarget({ t, status: "suspended" })}>Suspend</Button>}
            </div>) },
        ]} />
      <ConfirmDialog open={!!target} onOpenChange={(o) => !o && setTarget(null)} loading={mut.isPending}
        title={target?.status === "suspended" ? `Suspend ${target?.t.name}?` : `Activate ${target?.t.name}?`}
        description={target?.status === "suspended" ? "The storefront and dashboard become unavailable until reactivated." : "The store becomes publicly visible and its owner can sell."}
        confirmLabel={target?.status === "suspended" ? "Suspend" : "Activate"} destructive={target?.status === "suspended"}
        onConfirm={() => target && mut.mutate({ id: target.t.id, status: target.status })} />
    </>
  );
}
