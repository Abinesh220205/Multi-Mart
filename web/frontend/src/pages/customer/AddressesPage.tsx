import { MapPin, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { EmptyState, ErrorState, PageHeader, FullPageSpinner } from "@/components/common/feedback";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { AddressForm, type AddressValues } from "@/components/store/AddressForm";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { api } from "@/services/api";
import type { Address } from "@/types";

export default function AddressesPage() {
  usePageTitle("My addresses");
  const q = useGet<Address[]>(["addresses"], "/customers/me/addresses");
  const [editing, setEditing] = useState<Address | "new" | null>(null);
  const [toDelete, setToDelete] = useState<Address | null>(null);
  const save = useApiMutation((v: AddressValues) => (editing && editing !== "new" ? api.patch(`/customers/me/addresses/${editing.id}`, v) : api.post("/customers/me/addresses", v)).then((r) => r.data),
    { invalidate: [["addresses"]], success: "Address saved", onSuccess: () => setEditing(null) });
  const del = useApiMutation((id: string) => api.delete(`/customers/me/addresses/${id}`).then((r) => r.data), { invalidate: [["addresses"]], success: "Address removed", onSuccess: () => setToDelete(null) });
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  return (
    <>
      <PageHeader title="Addresses" actions={!editing && <Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" />Add address</Button>} />
      {editing && <Card className="mb-4"><CardContent className="p-5"><AddressForm key={editing === "new" ? "new" : editing.id} initial={editing === "new" ? null : editing} onSubmit={(v) => save.mutate(v)} loading={save.isPending} onCancel={() => setEditing(null)} /></CardContent></Card>}
      {!q.data?.length && !editing ? <EmptyState icon={MapPin} title="No saved addresses" description="Add one now to speed up checkout." /> : (
        <div className="grid gap-3 sm:grid-cols-2">
          {q.data?.map((a) => (
            <Card key={a.id}><CardContent className="space-y-1 p-4 text-sm">
              <div className="flex items-center gap-2"><p className="font-medium">{a.full_name}</p>{a.label && <Badge variant="neutral">{a.label}</Badge>}{a.is_default && <Badge>Default</Badge>}</div>
              <p className="text-muted-foreground">{a.line1}{a.line2 ? `, ${a.line2}` : ""}</p><p className="text-muted-foreground">{a.city}, {a.state} {a.postal_code}, {a.country}</p><p className="text-muted-foreground">{a.phone}</p>
              <div className="flex gap-1 pt-2"><Button size="sm" variant="outline" onClick={() => setEditing(a)}><Pencil className="h-3 w-3" />Edit</Button><Button size="sm" variant="ghost" onClick={() => setToDelete(a)}><Trash2 className="h-3 w-3 text-destructive" />Delete</Button></div>
            </CardContent></Card>))}
        </div>)}
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title="Delete this address?" description="Past orders keep the address they shipped to." confirmLabel="Delete" destructive loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete.id)} />
    </>
  );
}
