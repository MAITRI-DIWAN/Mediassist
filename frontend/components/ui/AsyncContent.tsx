import type { ReactNode } from "react";
import { StateMessage } from "./StateMessage";

/** The slice of a TanStack `useQuery` result this component needs (so any query result can be passed straight in). */
type QueryState<T> = { data: T | undefined; error: Error | null };

type AsyncContentProps<T> = {
  state: QueryState<T>;
  loadingLabel?: string;
  /** Shown instead of children when `isEmpty(data)` is true. */
  empty?: ReactNode;
  isEmpty?: (data: T) => boolean;
  children: (data: T) => ReactNode;
};

/**
 * Renders the loading / error / empty states of a `useQuery` result, then `children(data)`.
 * Cached data keeps showing while it refreshes in the background, and also if a background refresh fails.
 */
export function AsyncContent<T>({ state, loadingLabel, empty, isEmpty, children }: AsyncContentProps<T>) {
  if (state.data === undefined) {
    return state.error ? (
      <StateMessage variant="error">{state.error.message}</StateMessage>
    ) : (
      <StateMessage variant="loading">{loadingLabel}</StateMessage>
    );
  }
  if (isEmpty?.(state.data)) return <StateMessage variant="empty">{empty}</StateMessage>;
  return <>{children(state.data)}</>;
}
