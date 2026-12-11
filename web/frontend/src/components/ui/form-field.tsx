import * as React from "react";
import { cn } from "@/utils/cn";
import { Label } from "@/components/ui/label";

export const NativeSelect = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(({ className, children, ...props }, ref) => (
  <select ref={ref}
    className={cn("flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50", className)}
    {...props}>{children}</select>
));
NativeSelect.displayName = "NativeSelect";

/** Label + control + validation message. */
export function Field({ label, error, hint, children, className }: { label?: string; error?: string; hint?: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("space-y-1.5", className)}>
      {label && <Label>{label}</Label>}
      {children}
      {hint && !error && <p className="text-xs text-muted-foreground">{hint}</p>}
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}

/** Native checkbox: works with react-hook-form's `register` (the Radix checkbox is a button and does not). */
export const NativeCheckbox = React.forwardRef<HTMLInputElement, Omit<React.InputHTMLAttributes<HTMLInputElement>, "type">>(({ className, ...props }, ref) => (
  <input type="checkbox" ref={ref} className={cn("h-4 w-4 shrink-0 rounded border-input accent-[hsl(var(--primary))]", className)} {...props} />
));
NativeCheckbox.displayName = "NativeCheckbox";
