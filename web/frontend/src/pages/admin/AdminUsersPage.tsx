import { zodResolver } from "@hookform/resolvers/zod";
import { Plus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { SearchBar } from "@/components/common/SearchBar";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useDebounced, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, titleCase } from "@/lib/utils";
import { api } from "@/services/api";
import type { AdminUser } from "@/types";

const schema = z.object({ email: z.string().email(), full_name: z.string().min(2), password: z.string().min(8, "At least 8 characters") });
type Values = z.infer<typeof schema>;

export default function AdminUsersPage() {
  usePageTitle("Users");
  const { session } = useAuth();
  const [q, setQ] = useState("");
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const dq = useDebounced(q);
  const query = usePaged<AdminUser>(["admin", "users"], "/admin/users", { q: dq, account_type: type, page, page_size: 20 });
  const toggle = useApiMutation((u: AdminUser) => api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active }).then((r) => r.data), { invalidate: [["admin", "users"]], success: "User updated" });
  const { register, handleSubmit, reset, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });
  const create = useApiMutation((v: Values) => api.post("/admin/users", v).then((r) => r.data), { invalidate: [["admin", "users"]], success: "Admin created", onSuccess: () => { setOpen(false); reset(); } });

  return (
    <>
      <PageHeader title="Users" description="Every account on the platform" actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" />New admin</Button>} />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <SearchBar value={q} onChange={(v) => { setQ(v); setPage(1); }} placeholder="Search name or email" />
        <NativeSelect className="sm:w-44" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }} aria-label="Account type">
          <option value="">All types</option><option value="super_admin">Super admin</option><option value="tenant_user">Store users</option><option value="customer">Customers</option>
        </NativeSelect>
      </div>
      <DataTable query={query} rowKey={(u) => u.id} onPage={setPage}
        columns={[
          { header: "User", cell: (u) => <div><p className="font-medium">{u.full_name}</p><p className="text-xs text-muted-foreground">{u.email}</p></div> },
          { header: "Type", hideOnMobile: true, cell: (u) => titleCase(u.account_type) },
          { header: "Status", cell: (u) => <StatusBadge status={u.is_active ? "active" : "inactive"} /> },
          { header: "Last login", hideOnMobile: true, cell: (u) => formatDate(u.last_login_at, true) },
          { header: "", className: "text-right", cell: (u) => u.id === session?.user.id ? <span className="text-xs text-muted-foreground">You</span> : <Button size="sm" variant="outline" onClick={() => toggle.mutate(u)}>{u.is_active ? "Deactivate" : "Activate"}</Button> },
        ]} />
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>New platform admin</DialogTitle></DialogHeader>
          <form className="space-y-3" onSubmit={handleSubmit((v) => create.mutate(v))} noValidate>
            <Field label="Full name" error={errors.full_name?.message}><Input {...register("full_name")} /></Field>
            <Field label="Email" error={errors.email?.message}><Input type="email" {...register("email")} /></Field>
            <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
            <DialogFooter><Button type="submit" loading={create.isPending}>Create admin</Button></DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
