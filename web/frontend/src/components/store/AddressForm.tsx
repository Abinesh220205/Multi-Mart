import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Field, NativeCheckbox } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import type { Address } from "@/types";

const schema = z.object({
  label: z.string().max(50).optional(),
  full_name: z.string().min(1, "Required").max(150),
  phone: z.string().min(7, "Enter a valid phone").max(30),
  line1: z.string().min(1, "Required").max(200),
  line2: z.string().max(200).optional(),
  city: z.string().min(1, "Required"),
  state: z.string().min(1, "Required"),
  postal_code: z.string().min(3, "Required").max(20),
  country: z.string().length(2, "2-letter code, e.g. IN"),
  is_default: z.boolean(),
});
export type AddressValues = z.infer<typeof schema>;

export function AddressForm({ initial, onSubmit, loading, submitLabel = "Save address", onCancel }: { initial?: Address | null; onSubmit: (v: AddressValues) => void; loading?: boolean; submitLabel?: string; onCancel?: () => void }) {
  const { register, handleSubmit, formState: { errors } } = useForm<AddressValues>({
    resolver: zodResolver(schema),
    defaultValues: { label: initial?.label ?? "", full_name: initial?.full_name ?? "", phone: initial?.phone ?? "", line1: initial?.line1 ?? "", line2: initial?.line2 ?? "", city: initial?.city ?? "", state: initial?.state ?? "", postal_code: initial?.postal_code ?? "", country: initial?.country ?? "IN", is_default: initial?.is_default ?? false },
  });
  return (
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={handleSubmit((v) => onSubmit({ ...v, label: v.label || undefined, line2: v.line2 || undefined }))} noValidate>
      <Field label="Full name" error={errors.full_name?.message}><Input autoComplete="name" {...register("full_name")} /></Field>
      <Field label="Phone" error={errors.phone?.message}><Input type="tel" autoComplete="tel" {...register("phone")} /></Field>
      <Field className="sm:col-span-2" label="Address line 1" error={errors.line1?.message}><Input autoComplete="address-line1" {...register("line1")} /></Field>
      <Field className="sm:col-span-2" label="Address line 2 (optional)"><Input autoComplete="address-line2" {...register("line2")} /></Field>
      <Field label="City" error={errors.city?.message}><Input autoComplete="address-level2" {...register("city")} /></Field>
      <Field label="State" error={errors.state?.message}><Input autoComplete="address-level1" {...register("state")} /></Field>
      <Field label="Postal code" error={errors.postal_code?.message}><Input autoComplete="postal-code" {...register("postal_code")} /></Field>
      <Field label="Country" error={errors.country?.message}><Input maxLength={2} className="uppercase" {...register("country")} /></Field>
      <Field label="Label (optional)"><Input placeholder="Home, Office…" {...register("label")} /></Field>
      <label className="flex items-center gap-2 self-end pb-2 text-sm"><NativeCheckbox {...register("is_default")} /> Make default</label>
      <div className="flex gap-2 sm:col-span-2"><Button type="submit" loading={loading}>{submitLabel}</Button>{onCancel && <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>}</div>
    </form>
  );
}
