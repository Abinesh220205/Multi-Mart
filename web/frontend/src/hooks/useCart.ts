import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { Cart } from "@/types";

export function useCart() {
  const { session, scope } = useAuth();
  const enabled = session?.role === "customer" && scope.startsWith("store:");
  return useQuery({ queryKey: ["cart", scope], queryFn: async () => (await api.get<Cart>("/cart")).data, enabled });
}
