"use client";

import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button, Card } from "@/components/ui";
import { forgotPassword } from "@/lib/api";

export function ForgotPasswordForm() {
  const [email, setEmail] = useState("");
  const send = useMutation({ mutationFn: forgotPassword });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    send.mutate(email.trim());
  }

  return (
    <Card sx={{ maxWidth: 440, mx: "auto", p: 3.5 }}>
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2.25}>
          <Typography variant="h5" component="h2">
            Forgot your password?
          </Typography>
          {send.isSuccess ? (
            <Alert severity="success">If that address has an account, we have sent a link to choose a new password. It works once and expires in 30 minutes.</Alert>
          ) : (
            <>
              <Typography variant="body2" color="text.secondary">
                Enter your e-mail and we will send you a link to choose a new one.
              </Typography>
              {send.error && <Alert severity="error">{send.error.message}</Alert>}
              <TextField label="E-mail" type="email" autoComplete="email" required fullWidth autoFocus value={email} onChange={(e) => setEmail(e.target.value)} />
              <Button type="submit" fullWidth disabled={send.isPending || !email}>
                {send.isPending ? "Sending…" : "Send reset link"}
              </Button>
            </>
          )}
          <Typography variant="body2" color="text.secondary" align="center">
            <MuiLink component={Link} href="/login" underline="hover" sx={{ fontWeight: 600 }}>
              Back to sign in
            </MuiLink>
          </Typography>
        </Stack>
      </Box>
    </Card>
  );
}
