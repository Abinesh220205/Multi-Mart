import { useId } from "react";
import { cn } from "@/utils/cn";

/** MultiMart mark: a shopping bag carrying an "M". Pure SVG, so it stays sharp at any size. */
export function LogoMark({ className }: { className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 64 64" className={cn("h-9 w-9", className)} role="img" aria-label="MultiMart">
      <defs>
        <linearGradient id={`mm-${id}`} x1="4" y1="4" x2="60" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#4f46e5" /><stop offset=".55" stopColor="#9333ea" /><stop offset="1" stopColor="#ec4899" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill={`url(#mm-${id})`} />
      <path d="M22 26v-3a10 10 0 0 1 20 0v3" fill="none" stroke="#fff" strokeWidth="3.6" strokeLinecap="round" opacity=".92" />
      <path d="M13 27.5h38l-2.3 24.2a3 3 0 0 1-3 2.8H18.3a3 3 0 0 1-3-2.8z" fill="#fff" />
      <path d="M22.5 46.5V35l9.5 9 9.5-9v11.5" fill="none" stroke={`url(#mm-${id})`} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Logo({ className, light, size = "md" }: { className?: string; light?: boolean; size?: "sm" | "md" | "lg" }) {
  const mark = size === "lg" ? "h-11 w-11" : size === "sm" ? "h-7 w-7" : "h-9 w-9";
  const text = size === "lg" ? "text-2xl" : size === "sm" ? "text-base" : "text-xl";
  return (
    <span className={cn("inline-flex items-center gap-2.5 font-display font-extrabold tracking-tight", text, className)}>
      <LogoMark className={mark} />
      <span className={light ? "text-white" : "text-foreground"}>Multi<span className={light ? "text-fuchsia-300" : "bg-gradient-to-r from-indigo-600 to-fuchsia-500 bg-clip-text text-transparent"}>Mart</span></span>
    </span>
  );
}

/** A store's own logo, or a coloured monogram when none has been uploaded yet. */
export function StoreAvatar({ name, logoUrl, color = "#4f46e5", className }: { name: string; logoUrl?: string | null; color?: string; className?: string }) {
  if (logoUrl) {
    return <img src={logoUrl} alt={`${name} logo`} className={cn("h-10 w-10 rounded-xl bg-white object-contain ring-1 ring-black/5", className)} />;
  }
  const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("") || "S";
  return (
    <span aria-hidden className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-xl font-display text-sm font-bold text-white shadow-sm", className)}
      style={{ background: `linear-gradient(135deg, ${color}, ${color}cc 55%, #111827)` }}>{initials}</span>
  );
}
