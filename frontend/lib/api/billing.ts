import type { BillingSummary, Invoice, PaymentMethod } from "@/types/api";
import { request } from "./client";

export const getMyBilling = (signal?: AbortSignal) => request<BillingSummary>("/billing/summary", { signal });

/** Front desk: every invoice (names added by the gateway). */
export const getStaffInvoices = (signal?: AbortSignal) => request<Invoice[]>("/staff/invoices", { signal });

export const createInvoice = (body: { patient_id: string; description: string; amount_cents: number; due_in_days?: number }) =>
  request<Invoice>("/staff/invoices", { method: "POST", body });

/** Records a payment that was taken at the desk. Only an amount and a label: never card or bank numbers. */
export const recordPayment = (invoiceId: string, body: { amount_cents: number; method: PaymentMethod }) =>
  request<Invoice>(`/staff/invoices/${encodeURIComponent(invoiceId)}/payments`, { method: "POST", body });
