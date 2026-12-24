import { useQuery } from "@tanstack/react-query";
import { getDoctor, getDoctors, getSpecialties } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";

const FIVE_MINUTES = 5 * 60_000;

/** Specialities change rarely: cached for 5 minutes and shared by every component that asks. */
export function useSpecialties() {
  return useQuery({ queryKey: queryKeys.specialties, queryFn: ({ signal }) => getSpecialties(signal), staleTime: FIVE_MINUTES });
}

/** Doctor directory. Identical filters share one cache entry (home page, list page, booking wizard). */
export function useDoctors(filters: { specialty?: string; q?: string } = {}, options: { enabled?: boolean } = {}) {
  const normalized = { specialty: filters.specialty || undefined, q: filters.q || undefined };
  return useQuery({
    queryKey: queryKeys.doctors(normalized),
    queryFn: ({ signal }) => getDoctors(normalized, signal),
    enabled: options.enabled ?? true,
  });
}

/** One doctor with their open slots. Refreshed automatically after any booking change. */
export function useDoctor(id: string, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: queryKeys.doctor(id),
    queryFn: ({ signal }) => getDoctor(id, signal),
    enabled: (options.enabled ?? true) && Boolean(id),
  });
}
