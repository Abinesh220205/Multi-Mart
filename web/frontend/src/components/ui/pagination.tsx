import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from './button';
import { cn } from '@/utils/cn';

export interface PaginationProps {
  page: number;
  pages: number;
  total?: number;
  onPageChange: (page: number) => void;
  className?: string;
  variant?: 'default' | 'brand';
}

/** Compact page list: 1 ... 4 5 6 ... 20 */
export function pageWindow(page: number, pages: number): Array<number | 'gap'> {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const out: Array<number | 'gap'> = [1];
  const start = Math.max(2, page - 1);
  const end = Math.min(pages - 1, page + 1);
  if (start > 2) out.push('gap');
  for (let p = start; p <= end; p++) out.push(p);
  if (end < pages - 1) out.push('gap');
  out.push(pages);
  return out;
}

export function Pagination({ page, pages, total, onPageChange, className, variant = 'default' }: PaginationProps) {
  if (pages <= 1 && !total) return null;
  const active = variant === 'brand' ? 'brand' : 'default';
  return (
    <nav aria-label="Pagination" className={cn('flex flex-wrap items-center justify-between gap-3 text-sm', className)}>
      <p className="text-muted-foreground">
        {typeof total === 'number' ? `${total} result${total === 1 ? '' : 's'}` : ''}
        {pages > 1 ? `${typeof total === 'number' ? ' - ' : ''}page ${page} of ${pages}` : ''}
      </p>
      {pages > 1 && (
        <div className="flex items-center gap-1">
          <Button variant="outline" size="icon" className="h-8 w-8" disabled={page <= 1} onClick={() => onPageChange(page - 1)} aria-label="Previous page">
            <ChevronLeft className="h-4 w-4" />
          </Button>
          {pageWindow(page, pages).map((p, i) =>
            p === 'gap' ? (
              <span key={`gap-${i}`} className="px-1 text-muted-foreground" aria-hidden>
                ...
              </span>
            ) : (
              <Button
                key={p}
                size="icon"
                className="h-8 w-8"
                variant={p === page ? active : 'outline'}
                aria-current={p === page ? 'page' : undefined}
                onClick={() => onPageChange(p)}
              >
                {p}
              </Button>
            ),
          )}
          <Button variant="outline" size="icon" className="h-8 w-8" disabled={page >= pages} onClick={() => onPageChange(page + 1)} aria-label="Next page">
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}
    </nav>
  );
}
