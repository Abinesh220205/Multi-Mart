import { AlertCircle, Inbox, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/utils/cn";
import { getErrorMessage } from "@/services/api";
import { titleCase } from "@/lib/utils";

export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return <div className="space-y-2 p-4">{Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-10 w-full" />)}</div>;
}

export function EmptyState({ title, description, icon: Icon = Inbox, action }: { title: string; description?: string; icon?: LucideIcon; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-14 text-center">
      <div className="rounded-full bg-muted p-3"><Icon className="h-6 w-6 text-muted-foreground" /></div>
      <p className="font-medium">{title}</p>
      {description && <p className="max-w-sm text-sm text-muted-foreground">{description}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-14 text-center">
      <AlertCircle className="h-8 w-8 text-destructive" />
      <p className="font-medium">Couldn't load this data</p>
      <p className="text-sm text-muted-foreground">{getErrorMessage(error)}</p>
      {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function StatCard({ label, value, icon: Icon, hint, loading }: { label: string; value: ReactNode; icon?: LucideIcon; hint?: string; loading?: boolean }) {
  return (
    <Card>
      <CardContent className="flex items-start justify-between p-5">
        <div className="space-y-1">
          <p className="text-sm text-muted-foreground">{label}</p>
          {loading ? <Skeleton className="h-8 w-24" /> : <p className="font-display text-2xl font-bold">{value}</p>}
          {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
        </div>
        {Icon && <div className="rounded-xl bg-gradient-to-br from-primary/15 to-primary/5 p-2.5"><Icon className="h-5 w-5 text-primary" /></div>}
      </CardContent>
    </Card>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function FullPageSpinner() {
  return <div className="flex min-h-[50vh] items-center justify-center"><div className="h-8 w-8 animate-spin rounded-full border-4 border-muted border-t-primary" /></div>;
}

const ORDER_VARIANT: Record<string, "warning" | "info" | "purple" | "success" | "danger" | "neutral"> = {
  PENDING: "warning", CONFIRMED: "info", PROCESSING: "purple", SHIPPED: "info", DELIVERED: "success",
  CANCELLED: "danger", RETURN_REQUESTED: "warning", RETURNED: "neutral", REFUNDED: "neutral",
};
const GOOD = ["active", "paid", "captured", "success", "approved", "delivered"];
const WARN = ["pending", "trialing", "created", "unpaid", "partially_refunded", "past_due", "draft"];
const BAD = ["suspended", "failed", "cancelled", "rejected", "expired", "blocked", "inactive", "archived"];

export function StatusBadge({ status, className }: { status: string | null | undefined; className?: string }) {
  if (!status) return <Badge variant="neutral" className={className}>—</Badge>;
  const v = ORDER_VARIANT[status] ?? (GOOD.includes(status.toLowerCase()) ? "success" : WARN.includes(status.toLowerCase()) ? "warning" : BAD.includes(status.toLowerCase()) ? "danger" : "neutral");
  return <Badge variant={v} className={cn(className)}>{titleCase(status)}</Badge>;
}

export function DataCard({ children, className }: { children: ReactNode; className?: string }) {
  return <Card className={cn("overflow-hidden", className)}>{children}</Card>;
}
