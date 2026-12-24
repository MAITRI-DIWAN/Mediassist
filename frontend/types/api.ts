export type Role = "patient" | "doctor" | "staff" | "admin";

/** The signed-in account, as returned by the gateway. Never contains the password. */
export type User = {
  id: string;
  email: string;
  name: string;
  role: Role;
  patient_id: string | null;
  doctor_id: string | null;
  mfa_enabled?: boolean;
};

/** A row of the account list an admin sees. */
export type AdminUser = User & { is_active: boolean };

/** A slot on a staff screen: open or booked, with who it is booked for (name added by the gateway). */
export type ScheduleRow = {
  id: string;
  specialty: string;
  doctor_id: string;
  doctor: string;
  start: string;
  booked: boolean;
  patient_id: string | null;
  patient_name: string | null;
};

export type Specialty = {
  key: string;
  name: string;
  icon: string;
  description: string;
  doctor_count: number;
};

export type Slot = {
  id: string;
  specialty: string;
  doctor_id: string;
  doctor: string;
  start: string;
};

export type Doctor = {
  id: string;
  name: string;
  specialty: string;
  specialty_name: string;
  qualification: string;
  experience_years: number;
  languages: string[];
  location: string;
  bio: string;
  next_available: Slot | null;
  open_slot_count: number;
};

export type DoctorDetail = Doctor & { slots: Slot[] };

export type Rescheduled = { from: Slot; slot: Slot };

export type ChatReply = {
  session_id: string;
  agent: string;
  reply: string;
  handoff_to_human: boolean;
  awaiting_confirmation: boolean;
  data: Record<string, unknown>;
};

/** Shape of every error thrown by the API client. */
export interface ApiErrorShape {
  status: number;
  message: string;
}

// ---- records (a patient's own, read-only) ----
export type LabResult = { id: number; test: string; value: string; unit: string; reference_range: string; flag: "normal" | "high" | "low"; date: string };
export type Medication = { id: number; name: string; dose: string; schedule: string; prescribed_by: string; active: boolean };
export type Allergy = { id: number; substance: string; reaction: string; severity: string };
export type Visit = { id: number; date: string; doctor: string; specialty: string; summary: string };
export type RecordsSummary = { labs: LabResult[]; medications: Medication[]; allergies: Allergy[]; visits: Visit[] };

// ---- billing (money is whole cents) ----
export type InvoiceStatus = "paid" | "unpaid" | "partly_paid" | "overdue";
export type Invoice = {
  id: string;
  patient_id: string;
  patient_name?: string | null;
  description: string;
  amount_cents: number;
  paid_cents: number;
  balance_cents: number;
  issued_on: string;
  due_on: string;
  status: InvoiceStatus;
};
export type Insurance = {
  provider: string;
  plan: string;
  member_id_last4: string;
  coverage_percent: number;
  covers: string;
  excludes: string;
  valid_until: string;
  active: boolean;
};
export type BillingSummary = { invoices: Invoice[]; insurance: Insurance | null; balance_cents: number };
export type PaymentMethod = "cash" | "card" | "bank" | "insurance";

// ---- handoff queue (conversations the assistant passed to a person) ----
export type HandoffKind = "emergency" | "clinical" | "technical" | "other";
export type HandoffStatus = "open" | "claimed" | "resolved";
export type HandoffOutcome = "reached_patient" | "no_answer" | "advised_emergency_care" | "not_needed";
export type HandoffCase = {
  id: string;
  patient_id: string;
  patient_name: string | null;
  patient_email: string | null;
  kind: HandoffKind;
  reason: string;
  agent: string;
  status: HandoffStatus;
  alert_count: number;
  created_at: string;
  last_alert_at: string;
  claimed_by: string | null;
  resolved_by: string | null;
  outcome: HandoffOutcome | null;
  note: string | null;
};
