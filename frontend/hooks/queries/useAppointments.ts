import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useAuth } from "@/hooks/useAuth";
import { ApiError, bookSlot, cancelAppointment, getMyAppointments, rescheduleAppointment } from "@/lib/api";
import { bookingRelatedKeys, queryKeys } from "@/lib/queryKeys";

const NOT_SIGNED_IN = "Please sign in to continue.";

/** Refresh everything that shows appointments or slot availability. Also used after the AI assistant books. */
export function invalidateBookingData(queryClient: QueryClient): Promise<unknown> {
  return Promise.all(bookingRelatedKeys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}

/** The signed-in patient's appointments. The user id is part of the cache key. */
export function useMyAppointments() {
  const { user } = useAuth();
  const isPatient = user?.role === "patient";
  return useQuery({
    queryKey: queryKeys.appointments(user?.id),
    queryFn: ({ signal }) => getMyAppointments(signal),
    enabled: isPatient,
    staleTime: 0, // bookings are personal and change often: always re-check when the page is shown again
  });
}

/** Shared shape of the three write hooks: must be signed in, then refresh related data (even on failure, e.g.
 *  "slot no longer available", so the screen shows the truth). */
function useBookingMutation<TVars, TData>(run: (vars: TVars) => Promise<TData>) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (vars: TVars) => {
      if (!user) throw new ApiError(401, NOT_SIGNED_IN);
      return run(vars);
    },
    onSettled: () => invalidateBookingData(queryClient),
  });
}

export const useBookSlot = () => useBookingMutation((slotId: string) => bookSlot(slotId));

export const useCancelAppointment = () => useBookingMutation((slotId: string) => cancelAppointment(slotId));

export const useRescheduleAppointment = () =>
  useBookingMutation((v: { slotId: string; newSlotId: string }) => rescheduleAppointment(v.slotId, v.newSlotId));
