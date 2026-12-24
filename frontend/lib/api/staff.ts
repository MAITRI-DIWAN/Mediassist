import type { ScheduleRow } from "@/types/api";
import { request } from "./client";

const qs = (p: Record<string, string | undefined>) => {
  const s = new URLSearchParams(Object.entries(p).filter((e): e is [string, string] => !!e[1])).toString();
  return s ? `?${s}` : "";
};

/** A doctor's own slots (the gateway decides whose: the signed-in doctor's). */
export const getDoctorSchedule = (date?: string, signal?: AbortSignal) =>
  request<ScheduleRow[]>(`/doctor/schedule${qs({ date })}`, { signal });

/** Front desk: every booked appointment, optionally for one day. */
export const getStaffAppointments = (date?: string, signal?: AbortSignal) =>
  request<ScheduleRow[]>(`/staff/appointments${qs({ date })}`, { signal });
