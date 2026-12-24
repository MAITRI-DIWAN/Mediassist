"use client";

import { useQuery } from "@tanstack/react-query";
import { createContext, useMemo } from "react";
import { ApiError, getMe } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import type { User } from "@/types/api";

export type AuthContextValue = {
  /** The signed-in account, or null when signed out. */
  user: User | null;
  /** True until we know whether someone is signed in (first load). */
  loading: boolean;
  /** Set only when the server could not be reached (not when simply signed out). */
  error: string | null;
};

export const AuthContext = createContext<AuthContextValue>({ user: null, loading: true, error: null });

/**
 * The session lives in an HttpOnly cookie the browser sends automatically; JavaScript never sees the token.
 * `GET /auth/me` tells us who is signed in. A 401 simply means "signed out", not an error.
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const me = useQuery({
    queryKey: queryKeys.me,
    queryFn: async ({ signal }) => {
      try {
        return await getMe(signal);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 5 * 60_000,
  });

  const value = useMemo<AuthContextValue>(
    () => ({ user: me.data ?? null, loading: me.isPending, error: me.data === undefined && me.error ? me.error.message : null }),
    [me.data, me.isPending, me.error],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
