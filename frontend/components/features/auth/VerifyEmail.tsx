"use client";

import Alert from "@mui/material/Alert";
import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, Card, StateMessage } from "@/components/ui";
import { resendVerification, verifyEmail } from "@/lib/api";

/** Opens from the link in the confirmation e-mail: confirms the address once, then offers sign-in. */
export function VerifyEmail() {
  const token = useSearchParams().get("token") ?? "";
  const verify = useMutation({ mutationFn: verifyEmail });
  const resend = useMutation({ mutationFn: resendVerification });
  const [email, setEmail] = useState("");
  const started = useRef(false); // React strict mode runs effects twice: the link works once, so send it once

  useEffect(() => {
    if (token && !started.current) {
      started.current = true;
      verify.mutate(token);
    }
  }, [token, verify]);

  return (
    <Card sx={{ maxWidth: 440, mx: "auto", p: 3.5 }}>
      <Stack spacing={2.25}>
        <Typography variant="h5" component="h2">
          Confirm your e-mail
        </Typography>
        {!token && <Alert severity="error">This page needs the link from your confirmation e-mail.</Alert>}
        {token && (verify.isPending || verify.isIdle) && <StateMessage variant="loading">Confirming…</StateMessage>}
        {verify.isSuccess && (
          <>
            <Alert severity="success">Your e-mail address is confirmed. You can sign in now.</Alert>
            <Button href="/login" fullWidth>
              Sign in
            </Button>
          </>
        )}
        {(verify.isError || !token) && (
          <>
            {verify.error && <Alert severity="error">{verify.error.message}</Alert>}
            {resend.isSuccess ? (
              <Alert severity="success">If that address has an unconfirmed account, we have sent a new link.</Alert>
            ) : (
              <>
                <TextField label="E-mail" type="email" autoComplete="email" fullWidth value={email} onChange={(e) => setEmail(e.target.value)} />
                <Button fullWidth disabled={resend.isPending || !email} onClick={() => resend.mutate(email.trim())}>
                  Send a new link
                </Button>
              </>
            )}
          </>
        )}
        <Typography variant="body2" color="text.secondary" align="center">
          <MuiLink component={Link} href="/login" underline="hover" sx={{ fontWeight: 600 }}>
            Back to sign in
          </MuiLink>
        </Typography>
      </Stack>
    </Card>
  );
}
