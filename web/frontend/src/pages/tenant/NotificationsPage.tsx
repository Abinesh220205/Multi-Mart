import { Bell } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { useApiMutation, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate } from "@/lib/utils";
import { api } from "@/services/api";
import type { Notification } from "@/types";

export default function NotificationsPage() {
  usePageTitle("Notifications");
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const query = usePaged<Notification>(["notifications"], "/notifications", { page, page_size: 20 });
  const refresh = [["notifications"]];
  const readAll = useApiMutation(() => api.post("/notifications/read-all").then((r) => r.data), { invalidate: refresh, success: "All marked as read" });
  const readOne = useApiMutation((id: string) => api.patch(`/notifications/${id}/read`).then((r) => r.data), { invalidate: refresh, silentError: true });
  return (
    <>
      <PageHeader title="Notifications" actions={<Button variant="outline" onClick={() => readAll.mutate()} loading={readAll.isPending}>Mark all as read</Button>} />
      <DataTable query={query} rowKey={(n) => n.id} onPage={setPage} emptyIcon={Bell} emptyTitle="You're all caught up"
        onRowClick={(n) => { if (!n.is_read) readOne.mutate(n.id); if (n.data?.order_id) navigate(`/dashboard/orders/${n.data.order_id}`); }}
        columns={[
          { header: "", className: "w-6", cell: (n) => !n.is_read ? <span className="block h-2 w-2 rounded-full bg-primary" aria-label="Unread" /> : null },
          { header: "Notification", cell: (n) => <div><p className={n.is_read ? "" : "font-semibold"}>{n.title}</p><p className="text-sm text-muted-foreground">{n.message}</p></div> },
          { header: "When", hideOnMobile: true, cell: (n) => <span className="whitespace-nowrap text-xs">{formatDate(n.created_at, true)}</span> },
        ]} />
    </>
  );
}
