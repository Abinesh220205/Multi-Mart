import { ScrollText } from "lucide-react";
import { useState } from "react";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader } from "@/components/common/feedback";
import { usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate } from "@/lib/utils";
import type { AuditLog } from "@/types";

/** Shared by the platform admin (all stores) and the store owner (own store). */
export default function AuditLogsPage({ url, description }: { url: string; description: string }) {
  usePageTitle("Audit log");
  const [page, setPage] = useState(1);
  const query = usePaged<AuditLog>(["audit", url], url, { page, page_size: 25 });
  return (
    <>
      <PageHeader title="Audit log" description={description} />
      <DataTable query={query} rowKey={(l) => l.id} onPage={setPage} emptyIcon={ScrollText} emptyTitle="No activity recorded yet"
        columns={[
          { header: "When", cell: (l) => <span className="whitespace-nowrap text-xs">{formatDate(l.created_at, true)}</span> },
          { header: "Action", cell: (l) => <span className="font-mono text-xs">{l.action}</span> },
          { header: "Entity", hideOnMobile: true, cell: (l) => <span className="text-xs">{l.entity_type ?? "—"}</span> },
          { header: "Details", hideOnMobile: true, cell: (l) => <code className="block max-w-xs truncate text-xs text-muted-foreground">{Object.keys(l.changes ?? {}).length ? JSON.stringify(l.changes) : "—"}</code> },
          { header: "IP", hideOnMobile: true, cell: (l) => <span className="text-xs">{l.ip ?? "—"}</span> },
        ]} />
    </>
  );
}

export const AdminAuditLogsPage = () => <AuditLogsPage url="/admin/audit-logs" description="Activity across all stores" />;
export const OwnerAuditLogsPage = () => <AuditLogsPage url="/tenants/me/audit-logs" description="Activity in your store" />;
