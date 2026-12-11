import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, EyeOff, ImagePlus, Link2, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { ErrorState, FullPageSpinner, PageHeader, StatusBadge } from "@/components/common/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeCheckbox, NativeSelect } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { useApiMutation, useGet, usePageTitle, usePaged } from "@/hooks/useApi";
import { formatDate, formatMoney } from "@/lib/utils";
import { api, getErrorMessage } from "@/services/api";
import { buildTree, flattenTree } from "@/lib/categories";
import type { Category, Product, Review, Variant } from "@/types";

const schema = z.object({
  name: z.string().min(2, "Enter a name").max(200),
  description: z.string().max(10000).optional(),
  category_id: z.string().optional(),
  price: z.coerce.number({ invalid_type_error: "Enter a price" }).positive("Must be greater than 0"),
  discount_percent: z.coerce.number().min(0).max(100),
  sku: z.string().max(64).optional(),
  status: z.enum(["draft", "active", "archived"]),
  is_featured: z.boolean(),
  initial_stock: z.coerce.number().int().min(0),
  low_stock_threshold: z.coerce.number().int().min(0).optional(),
});
type Values = z.infer<typeof schema>;

function parseAttrs(s: string): Record<string, string> {
  const out: Record<string, string> = {};
  s.split(",").map((p) => p.trim()).filter(Boolean).forEach((p) => { const [k, ...v] = p.split(":"); if (k && v.length) out[k.trim()] = v.join(":").trim(); });
  return out;
}
const attrsToText = (a: Record<string, string>) => Object.entries(a).map(([k, v]) => `${k}: ${v}`).join(", ");

function VariantDialog({ productId, variant, onClose }: { productId: string; variant: Variant | null; onClose: () => void }) {
  const { register, handleSubmit, formState: { errors } } = useForm<{ name: string; sku: string; price_override: string; attributes: string; stock: number; is_active: boolean }>({
    defaultValues: { name: variant?.name ?? "", sku: variant?.sku ?? "", price_override: variant?.price_override ?? "", attributes: attrsToText(variant?.attributes ?? {}), stock: 0, is_active: variant?.is_active ?? true },
  });
  const save = useApiMutation(async (v: { name: string; sku: string; price_override: string; attributes: string; stock: number; is_active: boolean }) => {
    const base = { name: v.name, sku: v.sku || null, attributes: parseAttrs(v.attributes), is_active: v.is_active };
    if (variant) {
      const body = { ...base, price_override: v.price_override ? v.price_override : null, clear_price_override: !v.price_override };
      return (await api.patch(`/products/${productId}/variants/${variant.id}`, body)).data;
    }
    return (await api.post(`/products/${productId}/variants`, { ...base, price_override: v.price_override || null, stock: Number(v.stock) || 0 })).data;
  }, { invalidate: [["product", productId], ["products"], ["subscription"]], success: variant ? "Variant updated" : "Variant added", onSuccess: onClose });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{variant ? "Edit variant" : "Add variant"}</DialogTitle></DialogHeader>
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate(v))}>
          <Field label="Name" error={errors.name?.message}><Input placeholder="e.g. Large / Blue" {...register("name", { required: "Required" })} /></Field>
          <Field label="SKU" hint="Leave blank to generate"><Input {...register("sku")} /></Field>
          <Field label="Price override" hint="Blank uses the product price"><Input type="number" step="0.01" min="0" {...register("price_override")} /></Field>
          {!variant && <Field label="Opening stock"><Input type="number" min={0} {...register("stock")} /></Field>}
          <Field className="sm:col-span-2" label="Attributes" hint="size: L, color: Blue"><Input {...register("attributes")} /></Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2"><NativeCheckbox {...register("is_active")} /> Available to buy</label>
          <DialogFooter className="sm:col-span-2"><Button type="submit" loading={save.isPending}>Save variant</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function ImagesCard({ product }: { product: Product }) {
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = () => { qc.invalidateQueries({ queryKey: ["product", product.id] }); qc.invalidateQueries({ queryKey: ["products"] }); };
  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    try {
      for (const f of Array.from(files)) {
        const fd = new FormData(); fd.append("file", f);
        await api.post(`/products/${product.id}/images`, fd);
      }
      refresh(); toast.success("Image uploaded");
    } catch (e) { toast.error(getErrorMessage(e)); } finally { setBusy(false); if (fileRef.current) fileRef.current.value = ""; }
  };
  const addUrl = useApiMutation(() => api.post(`/products/${product.id}/images/url`, { url, is_primary: product.images.length === 0 }).then((r) => r.data), { success: "Image added", onSuccess: () => { setUrl(""); refresh(); } });
  const remove = useApiMutation((id: string) => api.delete(`/products/${product.id}/images/${id}`).then((r) => r.data), { success: "Image removed", onSuccess: refresh });
  return (
    <Card>
      <CardHeader><CardTitle>Images</CardTitle></CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {product.images.map((img) => (
            <div key={img.id} className="group relative aspect-square overflow-hidden rounded-md border bg-muted">
              <img src={img.url} alt={img.alt ?? product.name} className="h-full w-full object-cover" />
              {img.is_primary && <span className="absolute left-1 top-1 inline-flex items-center gap-1 rounded bg-black/60 px-1.5 py-0.5 text-[10px] text-white"><Star className="h-3 w-3" />Primary</span>}
              <button type="button" aria-label="Remove image" onClick={() => remove.mutate(img.id)} className="absolute right-1 top-1 rounded bg-white/90 p-1 opacity-0 shadow transition group-hover:opacity-100 focus:opacity-100"><Trash2 className="h-4 w-4 text-destructive" /></button>
            </div>
          ))}
          {product.images.length === 0 && <p className="col-span-full text-sm text-muted-foreground">No images yet.</p>}
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif" multiple hidden onChange={(e) => upload(e.target.files)} />
          <Button type="button" variant="outline" loading={busy} onClick={() => fileRef.current?.click()}><ImagePlus className="h-4 w-4" />Upload images</Button>
          <div className="flex flex-1 gap-2"><Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="…or paste an image URL" aria-label="Image URL" /><Button type="button" variant="secondary" disabled={!/^https?:\/\//.test(url)} loading={addUrl.isPending} onClick={() => addUrl.mutate()}><Link2 className="h-4 w-4" />Add</Button></div>
        </div>
      </CardContent>
    </Card>
  );
}

function VariantsCard({ product, canWrite }: { product: Product; canWrite: boolean }) {
  const [editing, setEditing] = useState<Variant | "new" | null>(null);
  const [toDelete, setToDelete] = useState<Variant | null>(null);
  const del = useApiMutation((id: string) => api.delete(`/products/${product.id}/variants/${id}`).then((r) => r.data), { invalidate: [["product", product.id], ["products"]], success: "Variant removed", onSuccess: () => setToDelete(null) });
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between"><CardTitle>Variants</CardTitle>{canWrite && <Button size="sm" variant="outline" onClick={() => setEditing("new")}><Plus className="h-4 w-4" />Add variant</Button>}</CardHeader>
      <CardContent>
        <ul className="divide-y">
          {product.variants.map((v) => (
            <li key={v.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
              <div><p className="font-medium">{v.name}{v.is_default && <span className="ml-2 text-xs font-normal text-muted-foreground">(default)</span>}</p><p className="text-xs text-muted-foreground">{v.sku}{Object.keys(v.attributes).length > 0 && ` · ${attrsToText(v.attributes)}`}</p></div>
              <div className="flex items-center gap-3">
                <span>{formatMoney(v.effective_price)}</span><span className="text-muted-foreground">{v.available_stock} in stock</span>{!v.is_active && <StatusBadge status="inactive" />}
                {canWrite && <><Button size="icon" variant="ghost" aria-label={`Edit ${v.name}`} onClick={() => setEditing(v)}><Pencil className="h-4 w-4" /></Button>{!v.is_default && <Button size="icon" variant="ghost" aria-label={`Delete ${v.name}`} onClick={() => setToDelete(v)}><Trash2 className="h-4 w-4 text-destructive" /></Button>}</>}
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-muted-foreground">Adjust stock levels from the Inventory page.</p>
      </CardContent>
      {editing && <VariantDialog key={editing === "new" ? "new" : editing.id} productId={product.id} variant={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={`Remove ${toDelete?.name}?`} confirmLabel="Remove" destructive loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete.id)} />
    </Card>
  );
}

function ReviewsCard({ productId, canModerate }: { productId: string; canModerate: boolean }) {
  const q = usePaged<Review>(["product", productId, "reviews"], `/products/${productId}/reviews`, { page_size: 50 });
  const toggle = useApiMutation((r: Review) => api.patch(`/reviews/${r.id}/visibility`, null, { params: { visible: !r.is_visible } }).then((x) => x.data), { invalidate: [["product", productId, "reviews"]], success: "Review updated" });
  return (
    <Card>
      <CardHeader><CardTitle>Reviews</CardTitle></CardHeader>
      <CardContent>
        {!q.data?.items.length ? <p className="text-sm text-muted-foreground">No reviews yet.</p> : (
          <ul className="divide-y">{q.data.items.map((r) => (
            <li key={r.id} className="flex items-start justify-between gap-3 py-3 text-sm">
              <div><p className="font-medium">{"★".repeat(r.rating)}<span className="text-muted-foreground">{"★".repeat(5 - r.rating)}</span> {r.title}</p><p className="text-muted-foreground">{r.comment}</p><p className="text-xs text-muted-foreground">{r.customer_name} · {formatDate(r.created_at)}</p></div>
              <div className="flex items-center gap-2">{!r.is_visible && <StatusBadge status="hidden" />}{canModerate && <Button size="sm" variant="outline" onClick={() => toggle.mutate(r)}><EyeOff className="h-4 w-4" />{r.is_visible ? "Hide" : "Show"}</Button>}</div>
            </li>))}</ul>
        )}
      </CardContent>
    </Card>
  );
}

export default function ProductFormPage() {
  const { id } = useParams();
  const isNew = !id;
  usePageTitle(isNew ? "New product" : "Edit product");
  const navigate = useNavigate();
  const { can } = useAuth();
  const canWrite = can("products:write");
  const product = useGet<Product>(["product", id ?? ""], `/products/${id}`, undefined, { enabled: !isNew });
  const cats = useGet<Category[]>(["categories", "all"], "/categories");

  if (!isNew && product.isLoading) return <FullPageSpinner />;
  if (!isNew && product.isError) return <ErrorState error={product.error} onRetry={() => product.refetch()} />;
  return (
    <>
      <Link to="/dashboard/products" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="h-4 w-4" />Products</Link>
      <PageHeader title={isNew ? "New product" : product.data?.name ?? "Product"} description={isNew ? "Add images and variants after saving" : product.data?.slug} />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DetailsForm key={product.data?.id ?? "new"} product={product.data} categories={cats.data ?? []} canWrite={canWrite} onCreated={(p) => navigate(`/dashboard/products/${p.id}`, { replace: true })} />
          {product.data && <ImagesCard product={product.data} />}
          {product.data && <VariantsCard product={product.data} canWrite={canWrite} />}
        </div>
        <div>{product.data && <ReviewsCard productId={product.data.id} canModerate={can("reviews:moderate")} />}</div>
      </div>
    </>
  );
}

function DetailsForm({ product, categories, canWrite, onCreated }: { product?: Product; categories: Category[]; canWrite: boolean; onCreated: (p: Product) => void }) {
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: product ? { name: product.name, description: product.description ?? "", category_id: product.category_id ?? "", price: Number(product.price), discount_percent: Number(product.discount_percent), sku: product.sku, status: product.status as Values["status"], is_featured: product.is_featured, initial_stock: 0 }
      : { name: "", description: "", category_id: "", price: undefined as unknown as number, discount_percent: 0, sku: "", status: "active", is_featured: false, initial_stock: 0 },
  });
  const save = useApiMutation(async (v: Values) => {
    if (product) {
      const body = { name: v.name, description: v.description || null, category_id: v.category_id || null, clear_category: !v.category_id, price: v.price, discount_percent: v.discount_percent, sku: v.sku || null, status: v.status, is_featured: v.is_featured };
      return (await api.patch<Product>(`/products/${product.id}`, body)).data;
    }
    const body = { name: v.name, description: v.description || null, category_id: v.category_id || null, price: v.price, discount_percent: v.discount_percent, sku: v.sku || null, status: v.status, is_featured: v.is_featured, initial_stock: v.initial_stock, low_stock_threshold: v.low_stock_threshold ?? null };
    return (await api.post<Product>("/products", body)).data;
  }, { invalidate: [["products"], ["product"], ["subscription"]], success: product ? "Product saved" : "Product created", onSuccess: (p) => { if (!product) onCreated(p); } });

  return (
    <Card>
      <CardHeader><CardTitle>Details</CardTitle></CardHeader>
      <CardContent>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleSubmit((v) => save.mutate(v))} noValidate>
          <Field className="sm:col-span-2" label="Name" error={errors.name?.message}><Input disabled={!canWrite} {...register("name")} /></Field>
          <Field className="sm:col-span-2" label="Description" error={errors.description?.message}><Textarea rows={5} disabled={!canWrite} {...register("description")} /></Field>
          <Field label="Price" error={errors.price?.message}><Input type="number" step="0.01" min="0" disabled={!canWrite} {...register("price")} /></Field>
          <Field label="Discount %" error={errors.discount_percent?.message}><Input type="number" step="0.01" min="0" max="100" disabled={!canWrite} {...register("discount_percent")} /></Field>
          <Field label="Category"><NativeSelect disabled={!canWrite} {...register("category_id")}><option value="">Uncategorised</option>{flattenTree(buildTree(categories)).map(({ node, depth }) => <option key={node.id} value={node.id}>{"— ".repeat(depth)}{node.name}</option>)}</NativeSelect></Field>
          <Field label="SKU" hint="Blank = auto-generated" error={errors.sku?.message}><Input disabled={!canWrite} {...register("sku")} /></Field>
          <Field label="Status"><NativeSelect disabled={!canWrite} {...register("status")}><option value="active">Active (visible)</option><option value="draft">Draft</option><option value="archived">Archived</option></NativeSelect></Field>
          {!product && <Field label="Opening stock" error={errors.initial_stock?.message}><Input type="number" min={0} {...register("initial_stock")} /></Field>}
          {!product && <Field label="Low-stock alert at" error={errors.low_stock_threshold?.message}><Input type="number" min={0} {...register("low_stock_threshold")} /></Field>}
          <label className="flex items-center gap-2 text-sm sm:col-span-2"><NativeCheckbox disabled={!canWrite} {...register("is_featured")} /> Feature on the storefront home page</label>
          {canWrite && <div className="sm:col-span-2"><Button type="submit" loading={save.isPending}>{product ? "Save changes" : "Create product"}</Button></div>}
        </form>
      </CardContent>
    </Card>
  );
}
