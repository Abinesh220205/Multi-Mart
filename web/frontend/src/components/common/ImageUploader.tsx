import { ImagePlus, Loader2, Trash2, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { api, getErrorMessage } from "@/services/api";
import { cn } from "@/utils/cn";

interface Props {
  value: string | null | undefined;
  onChange: (url: string | null) => void;
  label?: string;
  hint?: string;
  /** "square" for logos / category images, "wide" for banners. */
  shape?: "square" | "wide";
  className?: string;
}

/** Uploads the original file (no client-side resizing or recompression) to the store's own folder and returns its URL. */
export function ImageUploader({ value, onChange, label, hint, shape = "square", className }: Props) {
  const ref = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) { toast.error("Please choose an image file (PNG, JPG or WebP)."); return; }
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post<{ url: string }>("/uploads/image", fd);
      onChange(data.url);
      toast.success("Image uploaded");
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusy(false);
      if (ref.current) ref.current.value = "";
    }
  };

  return (
    <div className={cn("space-y-1.5", className)}>
      {label && <p className="text-sm font-medium leading-none">{label}</p>}
      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); void upload(e.dataTransfer.files?.[0]); }}
        className={cn("relative flex items-center gap-4 rounded-xl border-2 border-dashed p-3 transition-colors", drag ? "border-primary bg-primary/5" : "border-input bg-muted/30")}
      >
        <div className={cn("relative flex shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white ring-1 ring-black/5", shape === "wide" ? "h-20 w-36" : "h-20 w-20")}>
          {value ? <img src={value} alt="" className={cn("h-full w-full", shape === "wide" ? "object-cover" : "object-contain")} /> : <ImagePlus className="h-7 w-7 text-muted-foreground" />}
          {busy && <div className="absolute inset-0 flex items-center justify-center bg-white/70"><Loader2 className="h-5 w-5 animate-spin" /></div>}
        </div>
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => ref.current?.click()} className="inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-60">
              <UploadCloud className="h-4 w-4" />{value ? "Replace" : "Upload"}
            </button>
            {value && (
              <button type="button" disabled={busy} onClick={() => onChange(null)} className="inline-flex h-9 items-center gap-2 rounded-md border px-3 text-sm font-medium hover:bg-muted">
                <Trash2 className="h-4 w-4" />Remove
              </button>
            )}
          </div>
          <p className="text-xs text-muted-foreground">{hint ?? "PNG, JPG or WebP, up to 8 MB. Uploaded at full quality — drag and drop works too."}</p>
        </div>
        <input ref={ref} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="sr-only" aria-label={label ?? "Upload image"} onChange={(e) => void upload(e.target.files?.[0])} />
      </div>
    </div>
  );
}
