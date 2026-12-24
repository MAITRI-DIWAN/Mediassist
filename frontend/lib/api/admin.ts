import type { AdminUser, Role } from "@/types/api";
import { request } from "./client";

export const listUsers = (signal?: AbortSignal) => request<AdminUser[]>("/admin/users", { signal });

export const createUser = (body: { name: string; email: string; password: string; role: Exclude<Role, "patient">; doctor_id?: string }) =>
  request<AdminUser>("/admin/users", { method: "POST", body });

export const setUserActive = (id: string, active: boolean) =>
  request<{ status: string }>(`/admin/users/${encodeURIComponent(id)}/${active ? "activate" : "deactivate"}`, { method: "POST" });

export const resetUserPassword = (id: string, newPassword: string) =>
  request<{ status: string }>(`/admin/users/${encodeURIComponent(id)}/reset-password`, { method: "POST", body: { new_password: newPassword } });

export const resetUserMfa = (id: string) => request<{ status: string }>(`/admin/users/${encodeURIComponent(id)}/reset-mfa`, { method: "POST" });
