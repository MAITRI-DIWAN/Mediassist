import type { Doctor, DoctorDetail, Slot, Specialty } from "@/types/api";
import { request } from "./client";

function query(params: Record<string, string | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) qs.set(k, v);
  const s = qs.toString();
  return s ? `?${s}` : "";
}

export const getSpecialties = (signal?: AbortSignal) => request<Specialty[]>("/specialties", { signal });

export const getDoctors = (params: { specialty?: string; q?: string } = {}, signal?: AbortSignal) =>
  request<Doctor[]>(`/doctors${query(params)}`, { signal });

export const getDoctor = (id: string, signal?: AbortSignal) =>
  request<DoctorDetail>(`/doctors/${encodeURIComponent(id)}`, { signal });

export const getSlots = (params: { specialty?: string; doctorId?: string; date?: string } = {}, signal?: AbortSignal) =>
  request<Slot[]>(`/slots${query({ specialty: params.specialty, doctor_id: params.doctorId, date: params.date })}`, {
    signal,
  });
