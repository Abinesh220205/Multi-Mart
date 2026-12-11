import { zodResolver } from "@hookform/resolvers/zod";
import { Pencil, Plus, Tag, Trash2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeCheckbox, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { Coupon } from "@/types";

const optNum = z.preprocess((v) => (v === "" || v === null || v === undefined ? undefined : v), z.coerce.number().positive().optional());
const optInt = z.preprocess((v) => (v === "" || v === null || v === undefined ? undefined : v), z.coerce.number().int().min(1).optional());
const schema = z.object({
  code: z.string().min(3, "At least 3 characters").max(40).regex(/^[A-Za-z0-9_-]+$/, "Letters, digits, - and _ only"),
  description: z.string().max(255).optional(),
  discount_type: z.enum(["percentage", "fixed"]),
  value: z.coerce.number().positive("Must be greater than 0"),
  min_order_value: z.coerce.number().min(0),
  max_discount: optNum,
  usage_limit: optInt,
  per_customer_limit: optInt,
  starts_at: z.string().optional(),
  expires_at: z.string().optional(),
  is_active: z.boolean(),
}).refine((v) => v.discount_type !== "percentage" || v.value <= 100, { path: ["value"], message: "Percentage cannot exceed 100" });
type Values = z.infer<typeof schema>;
const toLocal = (iso: string | null) => (iso ? new Date(new Date(iso).getTime() - new Date(iso).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "");
const toIso = (v?: string) => (v ? new Date(v).toISOString() : null);

function CouponDialog({ coupon, onClose }: { coupon: Coupon | null; onClose: () => void }) {
  const { register, handleSubmit, watch, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: coupon ? { code: coupon.code, description: coupon.description ?? "", discount_type: coupon.discount_type, value: Number(coupon.value), min_order_value: Number(coupon.min_order_value), max_discount: coupon.max_discount ? Number(coupon.max_discount) : undefined, usage_limit: coupon.usage_limit ?? undefined, per_customer_limit: coupon.per_customer_limit ?? undefined, starts_at: toLocal(coupon.starts_at), expires_at: toLocal(coupon.expires_at), is_active: coupon.is_active }
      : { code: "", description: "", discount_type: "percentage", value: undefined as unknown as number, min_order_value: 0, starts_at: "", expires_at: "", is_active: true },
  });
  const type = watch("discount_type");
  const save = useApiMutation((v: Values) => {
    const common = { description: v.description || null, value: v.value, min_order_value: v.min_order_value, max_discount: v.discount_type === "percentage" ? v.max_discount ?? null : null, usage_limit: v.usage_limit ?? null, per_customer_limit: v.per_customer_limit ?? null, starts_at: toIso(v.starts_at), expires_at: toIso(v.expires_at), is_active: v.is_active };
    return (coupon ? api.patch(`/coupons/${coupon.id}`, common) : api.post("/coupons", { ...common, code: v.code, discount_type: v.discount_type })).then((r) => r.data);
  }, { invalidate: [["coupons"]], success: coupon ? "Coupon updated" : "Coupon created", onSuccess: onClose });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent wide>
        <DialogHeader><DialogTitle>{coupon ? `Edit ${coupon.code}` : "New coupon"}</DialogTitle></DialogHeader>
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate(v))} noValidate>
          <Field label="Code" error={errors.code?.message}><Input disabled={!!coupon} className="uppercase" {...register("code")} /></Field>
          <Field label="Type"><NativeSelect disabled={!!coupon} {...register("discount_type")}><option value="percentage">Percentage off</option><option value="fixed">Fixed amount off</option></NativeSelect></Field>
          <Field label={type === "percentage" ? "Percent" : "Amount"} error={errors.value?.message}><Input type="number" step="0.01" {...register("value")} /></Field>
          <Field label="Minimum order value" error={errors.min_order_value?.message}><Input type="number" step="0.01" min="0" {...register("min_order_value")} /></Field>
          {type === "percentage" && <Field label="Maximum discount" hint="Optional cap" error={errors.max_discount?.message}><Input type="number" step="0.01" {...register("max_discount")} /></Field>}
          <Field label="Total usage limit" hint="Blank = unlimited" error={errors.usage_limit?.message}><Input type="number" min={1} {...register("usage_limit")} /></Field>
          <Field label="Per-customer limit" error={errors.per_customer_limit?.message}><Input type="number" min={1} {...register("per_customer_limit")} /></Field>
          <Field label="Starts"><Input type="datetime-local" {...register("starts_at")} /></Field>
          <Field label="Expires"><Input type="datetime-local" {...register("expires_at")} /></Field>
          <Field className="sm:col-span-2" label="Description"><Input {...register("description")} /></Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2"><NativeCheckbox {...register("is_active")} /> Active</label>
          <DialogFooter className="sm:col-span-2"><Button type="submit" loading={save.isPending}>Save coupon</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function CouponsPage() {
  usePageTitle("Coupons");
  const query = useGet<Coupon[]>(["coupons"], "/coupons");
  const [editing, setEditing] = useState<Coupon | "new" | null>(null);
  const [toDelete, setToDelete] = useState<Coupon | null>(null);
  const del = useApiMutation((id: string) => api.delete(`/coupons/${id}`).then((r) => r.data), { invalidate: [["coupons"]], success: "Coupon deleted", onSuccess: () => setToDelete(null) });
  return (
    <>
      <PageHeader title="Coupons" description="Discount codes customers can apply at checkout" actions={<Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" />New coupon</Button>} />
      <DataTable query={query} rowKey={(c) => c.id} emptyIcon={Tag} emptyTitle="No coupons yet"
        columns={[
          { header: "Code", cell: (c) => <div><p className="font-mono font-medium">{c.code}</p><p className="text-xs text-muted-foreground">{c.description}</p></div> },
          { header: "Discount", cell: (c) => c.discount_type === "percentage" ? `${Number(c.value)}%${c.max_discount ? ` (max ${formatMoney(c.max_discount)})` : ""}` : formatMoney(c.value) },
          { header: "Min order", hideOnMobile: true, cell: (c) => Number(c.min_order_value) > 0 ? formatMoney(c.min_order_value) : "—" },
          { header: "Used", hideOnMobile: true, cell: (c) => `${c.used_count}${c.usage_limit ? ` / ${c.usage_limit}` : ""}` },
          { header: "Expires", hideOnMobile: true, cell: (c) => formatDate(c.expires_at) },
          { header: "Status", cell: (c) => <StatusBadge status={c.is_active ? "active" : "inactive"} /> },
          { header: "", className: "text-right", cell: (c) => <div className="flex justify-end"><Button size="icon" variant="ghost" aria-label={`Edit ${c.code}`} onClick={() => setEditing(c)}><Pencil className="h-4 w-4" /></Button><Button size="icon" variant="ghost" aria-label={`Delete ${c.code}`} onClick={() => setToDelete(c)}><Trash2 className="h-4 w-4 text-destructive" /></Button></div> },
        ]} />
      {editing && <CouponDialog key={editing === "new" ? "new" : editing.id} coupon={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={`Delete ${toDelete?.code}?`} description="Customers can no longer use this code. Past orders are unaffected." confirmLabel="Delete" destructive loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete.id)} />
    </>
  );
}
