import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useEffect, type ReactNode } from "react";
import { useParams } from "react-router-dom";
import { api } from "@/services/api";
import { hexToHsl } from "@/lib/utils";
import { layoutOf, type StoreLayout } from "@/lib/storeThemes";
import type { PublicTenant } from "@/types";

interface StoreValue { slug: string; store: PublicTenant | undefined; isLoading: boolean; error: unknown; base: string; layout: StoreLayout }
const StoreContext = createContext<StoreValue | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  const { slug = "" } = useParams();
  const { data, isLoading, error } = useQuery({
    queryKey: ["store", slug],
    queryFn: async () => (await api.get<PublicTenant>("/tenants/public", { _scope: `store:${slug.toLowerCase()}` })).data,
    retry: false,
    enabled: !!slug,
  });

  useEffect(() => {
    const hsl = data?.storefront?.theme_color ? hexToHsl(data.storefront.theme_color) : null;
    if (!hsl) return;
    const root = document.documentElement;
    root.style.setProperty("--primary", hsl);
    root.style.setProperty("--ring", hsl);
    return () => { root.style.removeProperty("--primary"); root.style.removeProperty("--ring"); };
  }, [data]);

  useEffect(() => {
    if (data?.name) document.title = data.name;
    return () => { document.title = "MultiMart"; };
  }, [data?.name]);

  return <StoreContext.Provider value={{ slug, store: data, isLoading, error, base: `/store/${slug}`, layout: layoutOf(data?.storefront) }}>{children}</StoreContext.Provider>;
}

export function useStore(): StoreValue {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useStore must be used inside <StoreProvider>");
  return ctx;
}
