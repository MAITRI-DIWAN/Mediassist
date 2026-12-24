"use client";

import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Button, Card, PasswordField } from "@/components/ui";
import { useLogin } from "@/hooks/queries";
import { useAuth } from "@/hooks/useAuth";
import { MFA_PROMPT, MFA_WRONG_CODE } from "@/lib/api/auth";
import { registerHref, safeNext } from "@/lib/safeRedirect";

export function LoginForm() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const { user } = useAuth();
  const login = useLogin();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  // The password was right and this account has two-factor on: show the code box.
  const needsCode = login.error?.message === MFA_PROMPT || login.error?.message === MFA_WRONG_CODE;

  // Already signed in (or just signed in): go where the person was heading.
  useEffect(() => {
    if (user) router.replace(next);
  }, [user, next, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    // Read what is really in the boxes: a browser's autofill can fill them without React's state ever hearing about it.
    const form = new FormData(e.currentTarget as HTMLFormElement);
    const typedEmail = String(form.get("email") ?? email).trim();
    const typedPassword = String(form.get("password") ?? password);
    const typedCode = String(form.get("code") ?? code).trim();
    try {
      await login.mutateAsync({ email: typedEmail, password: typedPassword, ...(typedCode ? { code: typedCode } : {}) });
    } catch {
      /* the error is shown below from login.error */
    }
  }

  return (
    <Card sx={{ maxWidth: 440, mx: "auto", p: 3.5 }}>
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2.25}>
          <Typography variant="h5" component="h2">
            Sign in
          </Typography>
          {login.error && <Alert severity="error">{login.error.message}</Alert>}
          <TextField name="email" label="E-mail" type="email" autoComplete="email" required fullWidth autoFocus value={email} onChange={(e) => setEmail(e.target.value)} />
          <PasswordField name="password" label="Password" autoComplete="current-password" required fullWidth value={password} onChange={(e) => setPassword(e.target.value)} />
          {needsCode && (
            <TextField
              name="code"
              label="Authentication code"
              autoComplete="one-time-code"
              required
              fullWidth
              autoFocus
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 6 } }}
            />
          )}
          <Button type="submit" fullWidth disabled={login.isPending || !email || !password || (needsCode && code.length !== 6)}>
            {login.isPending ? "Signing in…" : "Sign in"}
          </Button>
          <Typography variant="body2" color="text.secondary" align="center">
            <MuiLink component={Link} href="/forgot-password" underline="hover">
              Forgot your password?
            </MuiLink>
          </Typography>
          <Typography variant="body2" color="text.secondary" align="center">
            New here?{" "}
            <MuiLink component={Link} href={registerHref(next)} underline="hover" sx={{ fontWeight: 600 }}>
              Create an account
            </MuiLink>
          </Typography>
        </Stack>
      </Box>
    </Card>
  );
}
