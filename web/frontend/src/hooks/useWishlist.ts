import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { Product } from "@/types";

export function useWishlist() {
  const { session, scope } = useAuth();
  return useQuery({ queryKey: ["wishlist", scope], queryFn: async () => (await api.get<Product[]>("/wishlist")).data, enabled: session?.role === "customer" && scope.startsWith("store:") });
}

export function useWishlistIds(): Set<string> {
  const { data } = useWishlist();
  return useMemo(() => new Set((data ?? []).map((p) => p.id)), [data]);
}
