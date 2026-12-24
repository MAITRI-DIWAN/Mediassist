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
import { useRegister } from "@/hooks/queries";
import { useAuth } from "@/hooks/useAuth";
import { isSignedInResult } from "@/lib/api";
import { loginHref, safeNext } from "@/lib/safeRedirect";

export function RegisterForm() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const { user } = useAuth();
  const register = useRegister();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  useEffect(() => {
    if (user) router.replace(next);
  }, [user, next, router]);

  const needsVerification = register.data !== undefined && !isSignedInResult(register.data);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    try {
      await register.mutateAsync({ name: name.trim(), email: email.trim(), password });
    } catch {
      /* the error is shown below from register.error */
    }
  }

  return (
    <Card sx={{ maxWidth: 440, mx: "auto", p: 3.5 }}>
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2.25}>
          <Typography variant="h5" component="h2">
            Create your account
          </Typography>
          {register.error && <Alert severity="error">{register.error.message}</Alert>}
          {needsVerification && (
            <Alert severity="success">
              Check your inbox. If this address can be used, we have sent a link to confirm it. After you confirm, you can sign in.
            </Alert>
          )}
          <TextField label="Full name" autoComplete="name" required fullWidth autoFocus value={name} onChange={(e) => setName(e.target.value)} />
          <TextField label="E-mail" type="email" autoComplete="email" required fullWidth value={email} onChange={(e) => setEmail(e.target.value)} />
          <PasswordField
            label="Password"
            autoComplete="new-password"
            required
            fullWidth
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            helperText="At least 10 characters, with a letter and a digit."
          />
          <Button type="submit" fullWidth disabled={register.isPending || needsVerification || !name.trim() || !email || !password}>
            {register.isPending ? "Creating account…" : "Create account"}
          </Button>
          <Typography variant="body2" color="text.secondary" align="center">
            Already have an account?{" "}
            <MuiLink component={Link} href={loginHref(next)} underline="hover" sx={{ fontWeight: 600 }}>
              Sign in
            </MuiLink>
          </Typography>
        </Stack>
      </Box>
    </Card>
  );
}
