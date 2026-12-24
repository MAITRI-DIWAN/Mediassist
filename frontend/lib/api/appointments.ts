import type { Rescheduled, Slot } from "@/types/api";
import { request } from "./client";

const id = encodeURIComponent;

/** Write endpoints answer with an envelope: {status, slot, from?}. The functions below unwrap it.
 *  Who is acting comes from the session cookie, never from the caller. */
type WriteEnvelope = { status: "booked" | "cancelled" | "rescheduled"; slot: Slot };
type RescheduleEnvelope = WriteEnvelope & { from: Slot };

export const getMyAppointments = (signal?: AbortSignal) => request<Slot[]>("/appointments", { signal });

export async function bookSlot(slotId: string): Promise<Slot> {
  const res = await request<WriteEnvelope>("/appointments", { method: "POST", body: { slot_id: slotId } });
  return res.slot;
}

export async function cancelAppointment(slotId: string): Promise<Slot> {
  const res = await request<WriteEnvelope>(`/appointments/${id(slotId)}`, { method: "DELETE" });
  return res.slot;
}

export async function rescheduleAppointment(slotId: string, newSlotId: string): Promise<Rescheduled> {
  const res = await request<RescheduleEnvelope>(`/appointments/${id(slotId)}/reschedule`, {
    method: "POST",
    body: { new_slot_id: newSlotId },
  });
  return { from: res.from, slot: res.slot };
}
