import { zodResolver } from "@hookform/resolvers/zod";
import { Pencil, Plus, Tags, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { ImageUploader } from "@/components/common/ImageUploader";
import { buildTree, flattenTree } from "@/lib/categories";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DataTable } from "@/components/common/DataTable";
import { PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeCheckbox, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useGet, usePageTitle } from "@/hooks/useApi";
import { api } from "@/services/api";
import type { Category } from "@/types";

const schema = z.object({ name: z.string().min(2).max(100), description: z.string().max(500).optional(), parent_id: z.string().optional(), sort_order: z.coerce.number().int().min(0), is_active: z.boolean() });
type Values = z.infer<typeof schema>;

function CategoryDialog({ category, all, onClose }: { category: Category | null; all: Category[]; onClose: () => void }) {
  const [image, setImage] = useState<string | null>(category?.image_url ?? null);
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { name: category?.name ?? "", description: category?.description ?? "", parent_id: category?.parent_id ?? "", sort_order: category?.sort_order ?? 0, is_active: category?.is_active ?? true },
  });
  // A category cannot become a child of itself or of one of its own descendants.
  const options = useMemo(() => {
    const flat = flattenTree(buildTree(all));
    if (!category) return flat;
    const banned = new Set<string>([category.id]);
    let grew = true;
    while (grew) { grew = false; for (const { node } of flat) if (node.parent_id && banned.has(node.parent_id) && !banned.has(node.id)) { banned.add(node.id); grew = true; } }
    return flat.filter(({ node }) => !banned.has(node.id));
  }, [all, category]);
  const save = useApiMutation((v: Values) => {
    const body = { ...v, description: v.description || null, parent_id: v.parent_id || null, image_url: image };
    return (category ? api.patch(`/categories/${category.id}`, body) : api.post("/categories", body)).then((r) => r.data);
  }, { invalidate: [["categories"]], success: category ? "Category updated" : "Category created", onSuccess: onClose });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader><DialogTitle>{category ? "Edit category" : "New category"}</DialogTitle></DialogHeader>
        <form className="space-y-3" onSubmit={handleSubmit((v) => save.mutate(v))} noValidate>
          <Field label="Name" error={errors.name?.message}><Input {...register("name")} /></Field>
          <Field label="Description"><Textarea rows={2} {...register("description")} /></Field>
          <ImageUploader label="Category image / logo" value={image} onChange={setImage} hint="Shown on the storefront category tiles and menus. Uploaded at full quality." />
          <Field label="Parent category" hint="Pick a parent to make this a sub-category. Sub-categories can have their own sub-categories."><NativeSelect {...register("parent_id")}><option value="">None (top level)</option>{options.map(({ node, depth }) => <option key={node.id} value={node.id}>{"— ".repeat(depth)}{node.name}</option>)}</NativeSelect></Field>
          <Field label="Sort order" error={errors.sort_order?.message}><Input type="number" min={0} {...register("sort_order")} /></Field>
          <label className="flex items-center gap-2 text-sm"><NativeCheckbox {...register("is_active")} /> Visible in the store</label>
          <DialogFooter><Button type="submit" loading={save.isPending}>Save</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function CategoriesPage() {
  usePageTitle("Categories");
  const { can } = useAuth();
  const canManage = can("categories:manage");
  const query = useGet<Category[]>(["categories", "all"], "/categories");
  const ordered = useMemo(() => flattenTree(buildTree(query.data ?? [])), [query.data]);
  const treeQuery = { ...query, data: ordered.length ? ordered.map((o) => o.node as Category) : query.data } as typeof query;
  const depthOf = useMemo(() => new Map(ordered.map((o) => [o.node.id, o.depth])), [ordered]);
  const [editing, setEditing] = useState<Category | "new" | null>(null);
  const [toDelete, setToDelete] = useState<Category | null>(null);
  const del = useApiMutation((id: string) => api.delete(`/categories/${id}`).then((r) => r.data), { invalidate: [["categories"], ["products"]], success: "Category deleted", onSuccess: () => setToDelete(null) });
  return (
    <>
      <PageHeader title="Categories" actions={canManage && <Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" />Add category</Button>} />
      <DataTable query={treeQuery} rowKey={(c) => c.id} emptyIcon={Tags} emptyTitle="No categories yet"
        columns={[
          { header: "Name", cell: (c) => { const d = depthOf.get(c.id) ?? 0; return (
            <div className="flex items-center gap-3" style={{ paddingLeft: d * 20 }}>
              {c.image_url ? <img src={c.image_url} alt="" className="h-10 w-10 rounded-lg object-cover ring-1 ring-black/5" /> : <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-muted text-sm font-bold text-muted-foreground">{c.name[0]}</span>}
              <div><p className="font-medium">{d > 0 && <span className="text-muted-foreground">↳ </span>}{c.name}</p><p className="text-xs text-muted-foreground">{c.slug}</p></div>
            </div>); } },
          { header: "Parent", hideOnMobile: true, cell: (c) => query.data?.find((p) => p.id === c.parent_id)?.name ?? "—" },
          { header: "Products", cell: (c) => c.product_count },
          { header: "Status", cell: (c) => <StatusBadge status={c.is_active ? "active" : "inactive"} /> },
          { header: "", className: "text-right", cell: (c) => canManage ? (
            <div className="flex justify-end"><Button size="icon" variant="ghost" aria-label={`Edit ${c.name}`} onClick={() => setEditing(c)}><Pencil className="h-4 w-4" /></Button><Button size="icon" variant="ghost" aria-label={`Delete ${c.name}`} onClick={() => setToDelete(c)}><Trash2 className="h-4 w-4 text-destructive" /></Button></div>) : null },
        ]} />
      {editing && <CategoryDialog key={editing === "new" ? "new" : editing.id} category={editing === "new" ? null : editing} all={query.data ?? []} onClose={() => setEditing(null)} />}
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={`Delete ${toDelete?.name}?`} description="Products in this category become uncategorised." confirmLabel="Delete" destructive loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete.id)} />
    </>
  );
}
