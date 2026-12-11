import type { Category } from "@/types";

export interface CategoryNode extends Category { children: CategoryNode[]; total: number }

/** Turns the flat category list into a tree. `total` counts products in the category and everything below it. */
export function buildTree(list: Category[]): CategoryNode[] {
  const map = new Map<string, CategoryNode>();
  list.forEach((c) => map.set(c.id, { ...c, children: [], total: c.product_count }));
  const roots: CategoryNode[] = [];
  map.forEach((n) => {
    const parent = n.parent_id ? map.get(n.parent_id) : undefined;
    if (parent) parent.children.push(n); else roots.push(n);
  });
  const sort = (nodes: CategoryNode[]) => {
    nodes.sort((a, b) => a.sort_order - b.sort_order || a.name.localeCompare(b.name));
    nodes.forEach((n) => sort(n.children));
  };
  const sum = (n: CategoryNode): number => { n.total = n.product_count + n.children.reduce((s, c) => s + sum(c), 0); return n.total; };
  sort(roots);
  roots.forEach(sum);
  return roots;
}

export function flattenTree(nodes: CategoryNode[], depth = 0): { node: CategoryNode; depth: number }[] {
  return nodes.flatMap((n) => [{ node: n, depth }, ...flattenTree(n.children, depth + 1)]);
}
