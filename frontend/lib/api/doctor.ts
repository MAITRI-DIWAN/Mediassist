import type { RecordsSummary, ScheduleRow, Visit } from "@/types/api";
import { request } from "./client";

const id = encodeURIComponent;

/** Open one of my own slots. `start` is "YYYY-MM-DD HH:MM" (clinic local time). */
export const addMySlot = (start: string) => request<ScheduleRow>("/doctor/slots", { method: "POST", body: { start } });

/** Remove one of my own slots, only while nobody has booked it. */
export const removeMySlot = (slotId: string) => request<{ status: string }>(`/doctor/slots/${id(slotId)}`, { method: "DELETE" });

/** Time off: removes my open slots in the period and lists the ones patients have already booked. */
export const takeLeave = (from_date: string, to_date: string) =>
  request<{ removed_open_slots: number; still_booked: ScheduleRow[] }>("/doctor/leave", { method: "POST", body: { from_date, to_date } });

/** The records of a patient I have an appointment with (the server refuses anyone else). */
export const getPatientRecords = (patientId: string, signal?: AbortSignal) =>
  request<RecordsSummary>(`/doctor/patients/${id(patientId)}/records`, { signal });

export const addVisitNote = (patientId: string, summary: string) =>
  request<Visit>(`/doctor/patients/${id(patientId)}/visits`, { method: "POST", body: { summary } });
