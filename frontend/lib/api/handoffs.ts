import type { HandoffCase, HandoffOutcome } from "@/types/api";
import { request } from "./client";

export const getHandoffs = (status: "active" | "resolved", signal?: AbortSignal) =>
  request<HandoffCase[]>(`/staff/handoffs?status=${status}`, { signal });

export const claimHandoff = (id: string) => request<{ status: string }>(`/staff/handoffs/${encodeURIComponent(id)}/claim`, { method: "POST" });

export const resolveHandoff = (id: string, body: { outcome: HandoffOutcome; note?: string }) =>
  request<{ status: string }>(`/staff/handoffs/${encodeURIComponent(id)}/resolve`, { method: "POST", body });
