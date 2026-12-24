"use client";

import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Badge, Button, Card, PasswordField } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { changePassword, mfaDisable, mfaEnable, mfaSetup } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";

function ChangePasswordCard() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const change = useMutation({
    mutationFn: changePassword,
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setAgain("");
    },
  });
  const mismatch = again !== "" && again !== next;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!mismatch) change.mutate({ current_password: current, new_password: next });
  }

  return (
    <Card sx={{ p: 3 }}>
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2}>
          <Typography variant="h6" component="h2">
            Change password
          </Typography>
          {change.isSuccess && <Alert severity="success">Password changed. You were signed out on all your other devices.</Alert>}
          {change.error && <Alert severity="error">{change.error.message}</Alert>}
          <PasswordField label="Current password" autoComplete="current-password" required fullWidth value={current} onChange={(e) => setCurrent(e.target.value)} />
          <PasswordField label="New password" autoComplete="new-password" required fullWidth value={next} onChange={(e) => setNext(e.target.value)} helperText="At least 10 characters, with a letter and a digit." />
          <PasswordField label="Repeat new password" autoComplete="new-password" required fullWidth value={again} onChange={(e) => setAgain(e.target.value)} error={mismatch} helperText={mismatch ? "The passwords do not match." : " "} />
          <Button type="submit" disabled={change.isPending || !current || !next || next !== again}>
            {change.isPending ? "Saving…" : "Change password"}
          </Button>
        </Stack>
      </Box>
    </Card>
  );
}

function TwoFactorCard({ enabled, required }: { enabled: boolean; required: boolean }) {
  const queryClient = useQueryClient();
  const refreshMe = () => queryClient.invalidateQueries({ queryKey: queryKeys.me });
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const setup = useMutation({ mutationFn: mfaSetup });
  const enable = useMutation({
    mutationFn: mfaEnable,
    onSuccess: async () => {
      setCode("");
      setup.reset();
      await refreshMe();
    },
  });
  const disable = useMutation({
    mutationFn: mfaDisable,
    onSuccess: async () => {
      setCode("");
      setPassword("");
      await refreshMe();
    },
  });
  const digits = (v: string) => v.replace(/\D/g, "").slice(0, 6);

  return (
    <Card sx={{ p: 3 }}>
      <Stack spacing={2}>
        <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
          <Typography variant="h6" component="h2">
            Two-factor authentication
          </Typography>
          <Badge tone={enabled ? "ok" : "neutral"}>{enabled ? "On" : "Off"}</Badge>
        </Stack>

        {!enabled && required && (
          <Alert severity="warning">Your role requires two-factor authentication. Until you turn it on you cannot use staff features.</Alert>
        )}

        {!enabled && !setup.data && (
          <>
            <Typography variant="body2" color="text.secondary">
              Adds a 6-digit code from an authenticator app (Google Authenticator, Microsoft Authenticator, Authy…) to every sign-in.
            </Typography>
            {setup.error && <Alert severity="error">{setup.error.message}</Alert>}
            <Button onClick={() => setup.mutate()} disabled={setup.isPending}>
              {setup.isPending ? "Preparing…" : "Set up two-factor"}
            </Button>
          </>
        )}

        {!enabled && setup.data && (
          <Box component="form" onSubmit={(e: FormEvent) => { e.preventDefault(); enable.mutate(code); }} noValidate>
            <Stack spacing={2}>
              <Typography variant="body2">
                1. In your authenticator app choose <b>Add account</b> and enter this key (or{" "}
                <a href={setup.data.otpauth_uri}>open it in the app</a> on your phone):
              </Typography>
              <Box component="code" sx={{ p: 1.25, bgcolor: "background.soft", borderRadius: 1, fontSize: 15, letterSpacing: "0.08em", wordBreak: "break-all" }}>
                {setup.data.secret}
              </Box>
              <Typography variant="body2">2. Type the 6-digit code the app shows to finish:</Typography>
              {enable.error && <Alert severity="error">{enable.error.message}</Alert>}
              <TextField label="6-digit code" autoComplete="one-time-code" required fullWidth value={code} onChange={(e) => setCode(digits(e.target.value))} slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 6 } }} />
              <Button type="submit" disabled={enable.isPending || code.length !== 6}>
                {enable.isPending ? "Checking…" : "Turn on two-factor"}
              </Button>
            </Stack>
          </Box>
        )}

        {enabled && (
          <Box component="form" onSubmit={(e: FormEvent) => { e.preventDefault(); disable.mutate({ password, code }); }} noValidate>
            <Stack spacing={2}>
              <Typography variant="body2" color="text.secondary">
                To turn it off, confirm with your password and a current code.
              </Typography>
              {disable.error && <Alert severity="error">{disable.error.message}</Alert>}
              <PasswordField label="Password" autoComplete="current-password" required fullWidth value={password} onChange={(e) => setPassword(e.target.value)} />
              <TextField label="6-digit code" autoComplete="one-time-code" required fullWidth value={code} onChange={(e) => setCode(digits(e.target.value))} slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 6 } }} />
              <Button type="submit" variant="danger" disabled={disable.isPending || !password || code.length !== 6}>
                {disable.isPending ? "Turning off…" : "Turn off two-factor"}
              </Button>
            </Stack>
          </Box>
        )}
      </Stack>
    </Card>
  );
}

export function AccountView() {
  const { user } = useAuth();
  if (!user) return null;
  const staffRole = user.role !== "patient";
  return (
    <Stack spacing={3} sx={{ maxWidth: 560, mx: "auto" }}>
      <Card sx={{ p: 3 }}>
        <Typography variant="h6" component="h2" gutterBottom>
          {user.name}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {user.email} · {user.role}
        </Typography>
      </Card>
      <ChangePasswordCard />
      <TwoFactorCard enabled={!!user.mfa_enabled} required={staffRole} />
    </Stack>
  );
}
