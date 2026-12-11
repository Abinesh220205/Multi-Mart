import type { UseQueryResult } from "@tanstack/react-query";
import { Inbox, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/feedback";
import type { Page } from "@/types";
import { cn } from "@/utils/cn";

export interface Column<T> { header: string; cell: (row: T) => ReactNode; className?: string; hideOnMobile?: boolean }

interface Props<T> {
  query: UseQueryResult<Page<T> | T[]>;
  columns: Column<T>[];
  rowKey: (row: T) => string;
  onPage?: (p: number) => void;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyIcon?: LucideIcon;
  emptyAction?: ReactNode;
  onRowClick?: (row: T) => void;
}

/** Table bound to a TanStack query that returns either a Page<T> or a plain array. */
export function DataTable<T>({ query, columns, rowKey, onPage, emptyTitle = "Nothing here yet", emptyDescription, emptyIcon = Inbox, emptyAction, onRowClick }: Props<T>) {
  const data = query.data;
  const rows: T[] = !data ? [] : Array.isArray(data) ? data : data.items;
  const paged = data && !Array.isArray(data) ? data : null;
  return (
    <Card className="overflow-hidden">
      {query.isLoading ? <TableSkeleton /> : query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : rows.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptyDescription} icon={emptyIcon} action={emptyAction} />
      ) : (
        <>
          <Table>
            <TableHeader><TableRow className="hover:bg-transparent">{columns.map((c) => <TableHead key={c.header} className={cn(c.hideOnMobile && "hidden md:table-cell", c.className)}>{c.header}</TableHead>)}</TableRow></TableHeader>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={rowKey(r)} className={cn(onRowClick && "cursor-pointer")} onClick={onRowClick ? () => onRowClick(r) : undefined}>
                  {columns.map((c) => <TableCell key={c.header} className={cn(c.hideOnMobile && "hidden md:table-cell", c.className)}>{c.cell(r)}</TableCell>)}
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {paged && onPage && paged.pages > 1 && <Pagination page={paged.page} pages={paged.pages} total={paged.total} onPageChange={onPage} className="border-t p-3" />}
        </>
      )}
    </Card>
  );
}
