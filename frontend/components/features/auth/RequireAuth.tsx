"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { SignInPrompt } from "@/components/features/auth/SignInPrompt";
import { StateMessage } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import type { Role } from "@/types/api";

/**
 * Guards a screen: shows a sign-in prompt when signed out, and a notice when the account's role may not use it.
 * This is a convenience for the person; the real access control is enforced by the gateway on every request.
 */
export function RequireAuth({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, loading, error } = useAuth();
  const path = usePathname();

  if (loading) return <StateMessage variant="loading" />;
  if (error) return <StateMessage variant="error">{`Cannot reach the server (${error}). Is the backend running?`}</StateMessage>;
  if (!user) return <SignInPrompt next={path} />;
  if (roles && !roles.includes(user.role)) {
    return <StateMessage variant="empty">This page is for {roles.join(" / ")} accounts. You are signed in as {user.role}.</StateMessage>;
  }
  return <>{children}</>;
}
