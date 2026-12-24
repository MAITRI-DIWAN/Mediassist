/**
 * Every TanStack Query key lives here, so invalidation can never drift from the queries it targets.
 * Keys that depend on who is signed in include the user id: signing in as someone else can never show the previous
 * person's data.
 */
export const queryKeys = {
  me: ["me"] as const,
  specialties: ["specialties"] as const,
  doctors: (filters: { specialty?: string; q?: string } = {}) => ["doctors", filters] as const,
  doctor: (id: string) => ["doctor", id] as const,
  appointments: (userId: string | undefined) => ["appointments", userId] as const,
  adminUsers: ["admin-users"] as const,
  records: (userId: string | undefined) => ["records", userId] as const,
  billing: (userId: string | undefined) => ["billing", userId] as const,
  staffInvoices: ["staff-invoices"] as const,
  patientChart: (userId: string | undefined, patientId: string) => ["patient-chart", userId, patientId] as const,
  handoffs: (view: "active" | "resolved") => ["handoffs", view] as const,
  schedule: (kind: "doctor" | "staff", userId: string | undefined, date: string) => ["schedule", kind, userId, date] as const,
};

/** Prefixes that must be refreshed after any booking change (they contain slot availability). */
export const bookingRelatedKeys = [["appointments"], ["doctors"], ["doctor"]] as const;

/** Prefixes holding one person's private data: removed from the cache whenever the signed-in user changes. */
export const userBoundKeys = [["appointments"], ["schedule"], ["admin-users"], ["records"], ["billing"], ["staff-invoices"], ["handoffs"], ["patient-chart"]] as const;
