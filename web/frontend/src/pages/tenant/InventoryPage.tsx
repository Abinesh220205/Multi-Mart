import { Boxes } from "lucide-react";
import { useState } from "react";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { SearchBar } from "@/components/common/SearchBar";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useDebounced, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, titleCase } from "@/lib/utils";
import { api } from "@/services/api";
import type { InventoryRow, StockMovement } from "@/types";

function AdjustDialog({ row, onClose }: { row: InventoryRow; onClose: () => void }) {
  const [mode, setMode] = useState<"delta" | "set">("delta");
  const [qty, setQty] = useState("");
  const [threshold, setThreshold] = useState(String(row.low_stock_threshold));
  const [reason, setReason] = useState("manual adjustment");
  const mut = useApiMutation(() => {
    const body: Record<string, unknown> = { variant_id: row.variant_id, reason };
    if (qty !== "") body[mode === "delta" ? "quantity_change" : "set_quantity"] = Number(qty);
    if (Number(threshold) !== row.low_stock_threshold) body.low_stock_threshold = Number(threshold);
    return api.patch(`/inventory/${row.product_id}`, body).then((r) => r.data);
  }, { invalidate: [["inventory"], ["products"], ["analytics"]], success: "Stock updated", onSuccess: onClose });
  const valid = (qty !== "" && Number.isInteger(Number(qty)) && (mode === "delta" || Number(qty) >= 0)) || Number(threshold) !== row.low_stock_threshold;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Adjust stock · {row.product_name}{row.variant_name !== "Default" ? ` – ${row.variant_name}` : ""}</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">On hand: <b>{row.quantity_on_hand}</b> · Reserved: <b>{row.quantity_reserved}</b> · Available: <b>{row.available}</b></p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Adjustment"><NativeSelect value={mode} onChange={(e) => setMode(e.target.value as "delta" | "set")}><option value="delta">Add / remove</option><option value="set">Set exact quantity</option></NativeSelect></Field>
          <Field label={mode === "delta" ? "Change (+/−)" : "New quantity"}><Input type="number" value={qty} onChange={(e) => setQty(e.target.value)} placeholder={mode === "delta" ? "e.g. 25 or -3" : "e.g. 100"} /></Field>
          <Field label="Low-stock threshold"><Input type="number" min={0} value={threshold} onChange={(e) => setThreshold(e.target.value)} /></Field>
          <Field label="Reason"><Input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
        </div>
        <DialogFooter><Button disabled={!valid || !reason.trim()} loading={mut.isPending} onClick={() => mut.mutate()}>Save</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function InventoryPage() {
  usePageTitle("Inventory");
  const { can } = useAuth();
  const canWrite = can("inventory:write");
  const [q, setQ] = useState("");
  const [low, setLow] = useState(false);
  const [page, setPage] = useState(1);
  const [mPage, setMPage] = useState(1);
  const [editing, setEditing] = useState<InventoryRow | null>(null);
  const dq = useDebounced(q);
  const stock = usePaged<InventoryRow>(["inventory"], "/inventory", { q: dq, low_stock: low || undefined, page, page_size: 20 });
  const moves = usePaged<StockMovement>(["inventory", "movements"], "/inventory/movements", { page: mPage, page_size: 20 });
  return (
    <>
      <PageHeader title="Inventory" description="Stock levels and the audit trail of every change" />
      <Tabs defaultValue="stock">
        <TabsList><TabsTrigger value="stock">Stock</TabsTrigger><TabsTrigger value="movements">Movements</TabsTrigger></TabsList>
        <TabsContent value="stock" className="space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <SearchBar value={q} onChange={(v) => { setQ(v); setPage(1); }} placeholder="Search product or SKU" />
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-[hsl(var(--primary))]" checked={low} onChange={(e) => { setLow(e.target.checked); setPage(1); }} />Low stock only</label>
          </div>
          <DataTable query={stock} rowKey={(r) => r.id} onPage={setPage} emptyIcon={Boxes} emptyTitle="No inventory records"
            columns={[
              { header: "Product", cell: (r) => <div><p className="font-medium">{r.product_name}</p><p className="text-xs text-muted-foreground">{r.variant_name !== "Default" ? `${r.variant_name} · ` : ""}{r.sku}</p></div> },
              { header: "On hand", cell: (r) => r.quantity_on_hand },
              { header: "Reserved", hideOnMobile: true, cell: (r) => r.quantity_reserved },
              { header: "Available", cell: (r) => <span className={r.is_low ? "font-semibold text-amber-700" : ""}>{r.available}</span> },
              { header: "Alert at", hideOnMobile: true, cell: (r) => r.low_stock_threshold },
              { header: "State", cell: (r) => r.available <= 0 ? <StatusBadge status="failed" /> : r.is_low ? <StatusBadge status="pending" /> : <StatusBadge status="active" /> },
              { header: "", className: "text-right", cell: (r) => canWrite ? <Button size="sm" variant="outline" onClick={() => setEditing(r)}>Adjust</Button> : null },
            ]} />
        </TabsContent>
        <TabsContent value="movements">
          <DataTable query={moves} rowKey={(m) => m.id} onPage={setMPage} emptyTitle="No stock movements yet"
            columns={[
              { header: "When", cell: (m) => <span className="whitespace-nowrap text-xs">{formatDate(m.created_at, true)}</span> },
              { header: "Type", cell: (m) => titleCase(m.movement_type) },
              { header: "On hand Δ", cell: (m) => <span className={m.quantity_change < 0 ? "text-destructive" : m.quantity_change > 0 ? "text-emerald-700" : ""}>{m.quantity_change > 0 ? "+" : ""}{m.quantity_change}</span> },
              { header: "Reserved Δ", hideOnMobile: true, cell: (m) => m.reserved_change },
              { header: "On hand after", hideOnMobile: true, cell: (m) => m.on_hand_after },
              { header: "Note", hideOnMobile: true, cell: (m) => <span className="text-muted-foreground">{m.note ?? "—"}</span> },
            ]} />
        </TabsContent>
      </Tabs>
      {editing && <AdjustDialog row={editing} onClose={() => setEditing(null)} />}
    </>
  );
}
