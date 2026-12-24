"use client";

import Alert from "@mui/material/Alert";
import MenuItem from "@mui/material/MenuItem";
import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import TextField from "@mui/material/TextField";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { AsyncContent, Badge, Button, Card, ConfirmDialog, PasswordField } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { createUser, listUsers, resetUserMfa, resetUserPassword, setUserActive } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import type { AdminUser } from "@/types/api";

type Action =
  | { kind: "create" }
  | { kind: "password"; user: AdminUser }
  | { kind: "mfa"; user: AdminUser }
  | { kind: "toggle"; user: AdminUser };

export function UsersAdmin() {
  const { user: me } = useAuth();
  const queryClient = useQueryClient();
  const users = useQuery({ queryKey: queryKeys.adminUsers, queryFn: ({ signal }) => listUsers(signal), staleTime: 0 });
  const refresh = () => queryClient.invalidateQueries({ queryKey: queryKeys.adminUsers });
  const [action, setAction] = useState<Action | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "staff", doctor_id: "" });
  const [newPassword, setNewPassword] = useState("");

  const close = () => {
    setAction(null);
    setNewPassword("");
    setForm({ name: "", email: "", password: "", role: "staff", doctor_id: "" });
    create.reset();
    reset.reset();
    toggle.reset();
    mfa.reset();
  };
  const done = async (message: string) => {
    setNotice(message);
    close();
    await refresh();
  };
  const create = useMutation({
    mutationFn: () => createUser({ ...form, role: form.role as "doctor" | "staff" | "admin", doctor_id: form.role === "doctor" ? form.doctor_id : undefined }),
    onSuccess: () => done("Account created."),
  });
  const reset = useMutation({ mutationFn: (u: AdminUser) => resetUserPassword(u.id, newPassword), onSuccess: () => done("Password reset. That person was signed out everywhere.") });
  const mfa = useMutation({ mutationFn: (u: AdminUser) => resetUserMfa(u.id), onSuccess: () => done("Two-factor reset. They set it up again after signing in.") });
  const toggle = useMutation({ mutationFn: (u: AdminUser) => setUserActive(u.id, !u.is_active), onSuccess: () => done("Account updated.") });

  return (
    <Stack spacing={2.5}>
      <Stack direction="row" sx={{ justifyContent: "space-between", alignItems: "center" }}>
        {notice ? <Alert severity="success" onClose={() => setNotice(null)} sx={{ flexGrow: 1, mr: 2 }}>{notice}</Alert> : <span />}
        <Button onClick={() => setAction({ kind: "create" })}>New staff account</Button>
      </Stack>

      <AsyncContent state={users}>
        {(rows) => (
          <Card sx={{ p: 0 }}>
            <TableContainer>
              <Table size="small" aria-label="Accounts">
                <TableHead>
                  <TableRow>
                    <TableCell>Name</TableCell>
                    <TableCell>E-mail</TableCell>
                    <TableCell>Role</TableCell>
                    <TableCell>2FA</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell align="right">Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {rows.map((u) => (
                    <TableRow key={u.id} hover>
                      <TableCell>{u.name}</TableCell>
                      <TableCell>{u.email}</TableCell>
                      <TableCell sx={{ textTransform: "capitalize" }}>{u.role}</TableCell>
                      <TableCell>{u.mfa_enabled ? "On" : "Off"}</TableCell>
                      <TableCell>
                        <Badge tone={u.is_active ? "ok" : "neutral"}>{u.is_active ? "Active" : "Deactivated"}</Badge>
                      </TableCell>
                      <TableCell align="right">
                        <Stack direction="row" spacing={0.5} sx={{ justifyContent: "flex-end", flexWrap: "wrap" }}>
                          {u.id !== me?.id && (
                            <>
                              <Button size="sm" variant="ghost" onClick={() => setAction({ kind: "password", user: u })}>Reset password</Button>
                              {u.mfa_enabled && <Button size="sm" variant="ghost" onClick={() => setAction({ kind: "mfa", user: u })}>Reset 2FA</Button>}
                              <Button size="sm" variant={u.is_active ? "danger" : "ghost"} onClick={() => setAction({ kind: "toggle", user: u })}>
                                {u.is_active ? "Deactivate" : "Activate"}
                              </Button>
                            </>
                          )}
                        </Stack>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Card>
        )}
      </AsyncContent>

      {action?.kind === "create" && (
        <ConfirmDialog
          title="New staff account"
          confirmLabel="Create account"
          busyLabel="Creating…"
          busy={create.isPending}
          confirmDisabled={!form.name || !form.email || !form.password || (form.role === "doctor" && !form.doctor_id)}
          error={create.error?.message}
          onConfirm={() => create.mutate()}
          onCancel={close}
        >
          <Stack spacing={2} sx={{ pt: 1 }}>
            <TextField label="Full name" required fullWidth value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <TextField label="E-mail" type="email" required fullWidth value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            <PasswordField label="Temporary password" autoComplete="new-password" required fullWidth value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} helperText="At least 10 characters, with a letter and a digit. Share it safely; they should change it." />
            <TextField select label="Role" fullWidth value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <MenuItem value="staff">Staff</MenuItem>
              <MenuItem value="doctor">Doctor</MenuItem>
              <MenuItem value="admin">Admin</MenuItem>
            </TextField>
            {form.role === "doctor" && <TextField label="Doctor id" required fullWidth value={form.doctor_id} onChange={(e) => setForm({ ...form, doctor_id: e.target.value })} helperText="The doctor record this account belongs to, for example doc-01." />}
          </Stack>
        </ConfirmDialog>
      )}

      {action?.kind === "password" && (
        <ConfirmDialog
          title={`Reset password for ${action.user.name}`}
          confirmLabel="Reset password"
          busyLabel="Saving…"
          busy={reset.isPending}
          confirmDisabled={newPassword.length < 10}
          error={reset.error?.message}
          onConfirm={() => reset.mutate(action.user)}
          onCancel={close}
        >
          <PasswordField sx={{ mt: 1 }} label="New password" autoComplete="new-password" fullWidth value={newPassword} onChange={(e) => setNewPassword(e.target.value)} helperText="They are signed out everywhere and use this to sign in." />
        </ConfirmDialog>
      )}

      {action?.kind === "mfa" && (
        <ConfirmDialog title={`Reset two-factor for ${action.user.name}?`} confirmLabel="Reset two-factor" busy={mfa.isPending} tone="danger" error={mfa.error?.message} onConfirm={() => mfa.mutate(action.user)} onCancel={close}>
          Use this when they lost their phone. They are signed out and must set two-factor up again. Check who is asking before you do this.
        </ConfirmDialog>
      )}

      {action?.kind === "toggle" && (
        <ConfirmDialog
          title={`${action.user.is_active ? "Deactivate" : "Activate"} ${action.user.name}?`}
          confirmLabel={action.user.is_active ? "Deactivate" : "Activate"}
          tone={action.user.is_active ? "danger" : "primary"}
          busy={toggle.isPending}
          error={toggle.error?.message}
          onConfirm={() => toggle.mutate(action.user)}
          onCancel={close}
        >
          {action.user.is_active ? "They are signed out immediately and cannot sign in until you activate the account again." : "They will be able to sign in again."}
        </ConfirmDialog>
      )}
    </Stack>
  );
}
