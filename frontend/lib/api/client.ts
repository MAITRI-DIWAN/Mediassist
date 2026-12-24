import axios, { isAxiosError, isCancel, type AxiosRequestConfig } from "axios";
import type { ApiErrorShape } from "@/types/api";

const UNAVAILABLE = "The service is temporarily unavailable, please try again.";
const UNREACHABLE = "Cannot reach the server. Please check your connection and try again.";
const TIMED_OUT = "The request took too long. Please try again.";

export class ApiError extends Error implements ApiErrorShape {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function messageFor(status: number, detail: unknown): string {
  if (status === 502 || status === 503 || status === 504) return UNAVAILABLE;
  if (status === 422) return "Please check your input and try again.";
  if (typeof detail === "string" && detail) return detail;
  return `Request failed (HTTP ${status})`;
}

/** One axios instance for the whole app. The browser only ever talks to /api (Next proxies it to the gateway). */
export const http = axios.create({
  baseURL: "/api",
  timeout: 30_000,
  headers: {
    "Cache-Control": "no-cache", // API answers are cached by TanStack Query, never by the browser
    "X-Requested-By": "mediassist", // required by the gateway on every state-changing request (CSRF defence)
  },
  withCredentials: true, // send the HttpOnly session cookie (same-origin through the Next.js proxy)
});

// Every failure becomes an ApiError with a patient-friendly message, so no component ever sees an AxiosError.
http.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (isCancel(error)) return Promise.reject(error); // aborted on purpose (query cancelled): not a failure
    if (isAxiosError(error)) {
      if (error.response) {
        const detail = (error.response.data as { detail?: unknown } | undefined)?.detail;
        return Promise.reject(new ApiError(error.response.status, messageFor(error.response.status, detail)));
      }
      return Promise.reject(new ApiError(0, error.code === "ECONNABORTED" ? TIMED_OUT : UNREACHABLE));
    }
    return Promise.reject(error);
  },
);

type RequestOptions = {
  method?: "GET" | "POST" | "DELETE";
  body?: unknown;
  /** Lets TanStack Query cancel the request (component unmounted, filter changed). */
  signal?: AbortSignal;
  /** Override the default 30s timeout (the AI assistant may legitimately take longer). */
  timeoutMs?: number;
};

export async function request<T>(
  path: string,
  { method = "GET", body, signal, timeoutMs }: RequestOptions = {},
): Promise<T> {
  const config: AxiosRequestConfig = {
    url: path,
    method,
    data: body,
    signal,
    timeout: timeoutMs,
  };
  const response = await http.request<T>(config);
  return response.data;
}
