import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryKey } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, getErrorMessage } from "@/services/api";
import type { Page } from "@/types";

export type Params = Record<string, string | number | boolean | undefined | null>;
const clean = (p?: Params) => Object.fromEntries(Object.entries(p ?? {}).filter(([, v]) => v !== undefined && v !== null && v !== ""));

export function useGet<T>(key: QueryKey, url: string, params?: Params, options: { enabled?: boolean } = {}) {
  return useQuery({ queryKey: [...key, clean(params)], queryFn: async () => (await api.get<T>(url, { params: clean(params) })).data, ...options });
}

export function usePaged<T>(key: QueryKey, url: string, params?: Params, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: [...key, clean(params)],
    queryFn: async () => (await api.get<Page<T>>(url, { params: clean(params) })).data,
    placeholderData: keepPreviousData,
    ...options,
  });
}

interface MutationOptions<TData> {
  invalidate?: QueryKey[];
  success?: string;
  onSuccess?: (data: TData) => void;
  silentError?: boolean;
}

/** POST/PATCH/PUT/DELETE helper with toast feedback and cache invalidation. */
export function useApiMutation<TData = unknown, TVars = void>(
  fn: (vars: TVars) => Promise<TData>,
  { invalidate = [], success, onSuccess, silentError }: MutationOptions<TData> = {},
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      invalidate.forEach((key) => qc.invalidateQueries({ queryKey: key }));
      if (success) toast.success(success);
      onSuccess?.(data);
    },
    onError: (err) => { if (!silentError) toast.error(getErrorMessage(err)); },
  });
}

export function useDebounced<T>(value: T, delay = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return v;
}

export function usePageTitle(title: string) {
  useEffect(() => { const prev = document.title; document.title = title; return () => { document.title = prev; }; }, [title]);
}
