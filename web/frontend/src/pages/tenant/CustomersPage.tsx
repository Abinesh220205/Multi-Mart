import { Users } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { SearchBar } from "@/components/common/SearchBar";
import { NativeSelect } from "@/components/ui/form-field";
import { useDebounced, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate } from "@/lib/utils";
import type { Customer } from "@/types";

export default function CustomersPage() {
  usePageTitle("Customers");
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const query = usePaged<Customer>(["customers"], "/customers", { q: dq, status, sort, page, page_size: 20 });
  return (
    <>
      <PageHeader title="Customers" description="People who have signed up to your store" />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <SearchBar value={q} onChange={(v) => { setQ(v); setPage(1); }} placeholder="Search name or email" />
        <NativeSelect className="sm:w-40" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All</option><option value="active">Active</option><option value="blocked">Blocked</option></NativeSelect>
        <NativeSelect className="sm:w-40" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort"><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="name">Name</option></NativeSelect>
      </div>
      <DataTable query={query} rowKey={(c) => c.id} onPage={setPage} emptyIcon={Users} emptyTitle="No customers yet" onRowClick={(c) => navigate(`/dashboard/customers/${c.id}`)}
        columns={[
          { header: "Customer", cell: (c) => <div><p className="font-medium">{c.full_name}</p><p className="text-xs text-muted-foreground">{c.email}</p></div> },
          { header: "Phone", hideOnMobile: true, cell: (c) => c.phone ?? "—" },
          { header: "Status", cell: (c) => <StatusBadge status={c.status} /> },
          { header: "Joined", hideOnMobile: true, cell: (c) => formatDate(c.created_at) },
        ]} />
    </>
  );
}
