import { zodResolver } from "@hookform/resolvers/zod";
import { Pencil, Plus, UserCog } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { titleCase } from "@/lib/utils";
import { api } from "@/services/api";
import type { Employee } from "@/types";

export const PERMISSION_LABELS: Record<string, string> = {
  "products:read": "View products", "products:write": "Create, edit and delete products", "categories:manage": "Manage categories",
  "inventory:read": "View inventory", "inventory:write": "Adjust inventory", "orders:read": "View all orders", "orders:read_assigned": "View assigned orders",
  "orders:update": "Update order status", "orders:assign": "Assign orders", "orders:refund": "Refund payments", "customers:read": "View customers",
  "customers:manage": "Manage customers", "coupons:manage": "Manage coupons", "analytics:read": "View analytics", "reviews:moderate": "Moderate reviews", "audit:read": "View audit log",
};
const GRANTABLE = Object.keys(PERMISSION_LABELS);
const STAFF_DEFAULTS = ["products:read", "orders:read_assigned", "orders:update", "inventory:read", "inventory:write", "customers:read"];

function PermissionPicker({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  return (
    <fieldset className="space-y-1">
      <legend className="mb-1 text-sm font-medium">Extra permissions</legend>
      <p className="mb-2 text-xs text-muted-foreground">Staff can always: {STAFF_DEFAULTS.map((p) => PERMISSION_LABELS[p].toLowerCase()).join(", ")}.</p>
      <div className="grid gap-1 sm:grid-cols-2">
        {GRANTABLE.filter((p) => !STAFF_DEFAULTS.includes(p)).map((p) => (
          <label key={p} className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-[hsl(var(--primary))]" checked={value.includes(p)} onChange={(e) => onChange(e.target.checked ? [...value, p] : value.filter((x) => x !== p))} />{PERMISSION_LABELS[p]}</label>
        ))}
      </div>
    </fieldset>
  );
}

const schema = z.object({ email: z.string().email(), full_name: z.string().min(1, "Required"), password: z.string().min(8, "At least 8 characters"), job_title: z.string().max(100).optional() });
type Values = z.infer<typeof schema>;

function EmployeeDialog({ employee, onClose }: { employee: Employee | null; onClose: () => void }) {
  const [perms, setPerms] = useState<string[]>(employee?.extra_permissions ?? []);
  const [title, setTitle] = useState(employee?.job_title ?? "");
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({ resolver: zodResolver(employee ? schema.partial() : schema) });
  const save = useApiMutation((v: Values) => (employee
    ? api.patch(`/tenants/me/employees/${employee.id}`, { job_title: title || null, extra_permissions: perms })
    : api.post("/tenants/me/employees", { ...v, job_title: v.job_title || null, extra_permissions: perms })).then((r) => r.data),
  { invalidate: [["employees"], ["subscription"]], success: employee ? "Employee updated" : "Employee added", onSuccess: onClose });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent wide>
        <DialogHeader><DialogTitle>{employee ? `Edit ${employee.full_name}` : "Add employee"}</DialogTitle></DialogHeader>
        <form className="space-y-4" onSubmit={handleSubmit((v) => save.mutate(v))} noValidate>
          {!employee && <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Full name" error={errors.full_name?.message}><Input {...register("full_name")} /></Field>
            <Field label="Email" error={errors.email?.message}><Input type="email" {...register("email")} /></Field>
            <Field label="Temporary password" error={errors.password?.message} hint="They can change it after signing in"><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
            <Field label="Job title"><Input {...register("job_title")} /></Field>
          </div>}
          {employee && <Field label="Job title"><Input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>}
          <PermissionPicker value={perms} onChange={setPerms} />
          <DialogFooter><Button type="submit" loading={save.isPending}>{employee ? "Save changes" : "Add employee"}</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function EmployeesPage() {
  usePageTitle("Employees");
  const query = useGet<Employee[]>(["employees"], "/tenants/me/employees");
  const [editing, setEditing] = useState<Employee | "new" | null>(null);
  const toggle = useApiMutation((e: Employee) => api.patch(`/tenants/me/employees/${e.id}`, { is_active: !e.is_active }).then((r) => r.data), { invalidate: [["employees"]], success: "Employee updated" });
  return (
    <>
      <PageHeader title="Employees" description="Staff accounts and what they can do" actions={<Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" />Add employee</Button>} />
      <DataTable query={query} rowKey={(e) => e.id} emptyIcon={UserCog} emptyTitle="No employees yet" emptyDescription="Add staff to help fulfil orders and manage stock."
        columns={[
          { header: "Employee", cell: (e) => <div><p className="font-medium">{e.full_name}</p><p className="text-xs text-muted-foreground">{e.email}{e.job_title ? ` · ${e.job_title}` : ""}</p></div> },
          { header: "Role", hideOnMobile: true, cell: (e) => titleCase(e.role) },
          { header: "Extra access", hideOnMobile: true, cell: (e) => <span className="text-xs text-muted-foreground">{e.extra_permissions.length ? e.extra_permissions.map((p) => PERMISSION_LABELS[p] ?? p).join(", ") : "—"}</span> },
          { header: "Status", cell: (e) => <StatusBadge status={e.is_active ? "active" : "inactive"} /> },
          { header: "", className: "text-right", cell: (e) => e.role === "owner" ? null : <div className="flex justify-end gap-1"><Button size="icon" variant="ghost" aria-label={`Edit ${e.full_name}`} onClick={() => setEditing(e)}><Pencil className="h-4 w-4" /></Button><Button size="sm" variant="outline" onClick={() => toggle.mutate(e)}>{e.is_active ? "Deactivate" : "Activate"}</Button></div> },
        ]} />
      {editing && <EmployeeDialog key={editing === "new" ? "new" : editing.id} employee={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </>
  );
}
