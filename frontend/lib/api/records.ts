import type { RecordsSummary } from "@/types/api";
import { request } from "./client";

/** The signed-in patient's labs, medicines, allergies and visits (the server decides whose: the session's). */
export const getMyRecords = (signal?: AbortSignal) => request<RecordsSummary>("/records", { signal });
