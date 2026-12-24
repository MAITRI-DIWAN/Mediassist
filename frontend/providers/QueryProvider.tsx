"use client";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { useState, type ReactNode } from "react";
import { ApiError } from "@/lib/api";
import { queryKeys, userBoundKeys } from "@/lib/queryKeys";

/** The session expired or was revoked while the page was open (any request answered 401): become signed-out everywhere. */
function endSessionOn401(client: QueryClient, error: unknown, isAuthCheck: boolean) {
  if (error instanceof ApiError && error.status === 401 && !isAuthCheck) {
    userBoundKeys.forEach((queryKey) => client.removeQueries({ queryKey }));
    client.setQueryData(queryKeys.me, null);
  }
}

function makeQueryClient() {
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({
      onError: (error, query) => endSessionOn401(client, error, query.queryKey[0] === queryKeys.me[0]),
    }),
    mutationCache: new MutationCache({ onError: (error) => endSessionOn401(client, error, false) }),
    defaultOptions: {
      queries: {
        staleTime: 30_000, // show cached data instantly, quietly refresh when older than 30s
        refetchOnWindowFocus: true,
        // Never retry a request the server understood and refused (4xx). Retry network/5xx twice with backoff.
        retry: (failureCount, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && failureCount < 2,
      },
      mutations: { retry: false }, // writes are never repeated automatically (no double booking)
    },
  });
  return client;
}

/** One QueryClient per browser session. Created with useState so it is never shared between server requests. */
export function QueryProvider({ children }: { children: ReactNode }) {
  const [client] = useState(makeQueryClient);
  return (
    <QueryClientProvider client={client}>
      {children}
      <ReactQueryDevtools initialIsOpen={false} buttonPosition="bottom-left" />
    </QueryClientProvider>
  );
}
