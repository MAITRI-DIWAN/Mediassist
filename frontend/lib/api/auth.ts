import type { User } from "@/types/api";
import { request } from "./client";

export const getMe = (signal?: AbortSignal) => request<User>("/auth/me", { signal });

/** The gateway answers 401 with this text when the password was right but the account needs its authenticator code. */
export const MFA_PROMPT = "Enter the 6-digit code from your authenticator app.";
export const MFA_WRONG_CODE = "Incorrect authentication code.";

export const login = (body: { email: string; password: string; code?: string }) =>
  request<User>("/auth/login", { method: "POST", body });

/** With e-mail verification on, sign-up answers `verification_sent` (same text for new and existing addresses) and does not sign in. */
export type RegisterResult = User | { status: "verification_sent" };
export const isSignedInResult = (r: RegisterResult): r is User => "id" in r;

export const register = (body: { name: string; email: string; password: string }) =>
  request<RegisterResult>("/auth/register", { method: "POST", body });

export const forgotPassword = (email: string) =>
  request<{ status: string }>("/auth/forgot-password", { method: "POST", body: { email } });
export const resetPasswordWithToken = (body: { token: string; new_password: string }) =>
  request<{ status: string }>("/auth/reset-password", { method: "POST", body });
export const verifyEmail = (token: string) => request<{ status: string }>("/auth/verify-email", { method: "POST", body: { token } });
export const resendVerification = (email: string) =>
  request<{ status: string }>("/auth/resend-verification", { method: "POST", body: { email } });

export const changePassword = (body: { current_password: string; new_password: string }) =>
  request<{ status: string }>("/auth/change-password", { method: "POST", body });
export const mfaSetup = () => request<{ secret: string; otpauth_uri: string }>("/auth/mfa/setup", { method: "POST" });
export const mfaEnable = (code: string) => request<{ status: string }>("/auth/mfa/enable", { method: "POST", body: { code } });
export const mfaDisable = (body: { password: string; code: string }) =>
  request<{ status: string }>("/auth/mfa/disable", { method: "POST", body });

export const logout = () => request<{ status: string }>("/auth/logout", { method: "POST" });
