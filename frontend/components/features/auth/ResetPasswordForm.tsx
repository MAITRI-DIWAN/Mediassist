"use client";

import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, Card, PasswordField } from "@/components/ui";
import { resetPasswordWithToken } from "@/lib/api";

export function ResetPasswordForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const reset = useMutation({ mutationFn: resetPasswordWithToken });
  const mismatch = again !== "" && again !== password;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!mismatch) reset.mutate({ token, new_password: password });
  }

  return (
    <Card sx={{ maxWidth: 440, mx: "auto", p: 3.5 }}>
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2.25}>
          <Typography variant="h5" component="h2">
            Choose a new password
          </Typography>
          {!token && <Alert severity="error">This page needs the link from your e-mail. Open the link again, or request a new one.</Alert>}
          {reset.isSuccess ? (
            <Alert severity="success">Your password has been changed and you were signed out everywhere. You can sign in now.</Alert>
          ) : (
            <>
              {reset.error && <Alert severity="error">{reset.error.message}</Alert>}
              <PasswordField label="New password" autoComplete="new-password" required fullWidth autoFocus value={password} onChange={(e) => setPassword(e.target.value)} helperText="At least 10 characters, with a letter and a digit." />
              <PasswordField label="Repeat new password" autoComplete="new-password" required fullWidth value={again} onChange={(e) => setAgain(e.target.value)} error={mismatch} helperText={mismatch ? "The passwords do not match." : " "} />
              <Button type="submit" fullWidth disabled={reset.isPending || !token || !password || password !== again}>
                {reset.isPending ? "Saving…" : "Change password"}
              </Button>
            </>
          )}
          <Typography variant="body2" color="text.secondary" align="center">
            <MuiLink component={Link} href={reset.isSuccess ? "/login" : "/forgot-password"} underline="hover" sx={{ fontWeight: 600 }}>
              {reset.isSuccess ? "Go to sign in" : "Request a new link"}
            </MuiLink>
          </Typography>
        </Stack>
      </Box>
    </Card>
  );
}
