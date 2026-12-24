"use client";

import Alert from "@mui/material/Alert";
import MenuItem from "@mui/material/MenuItem";
import Stack from "@mui/material/Stack";
import Tab from "@mui/material/Tab";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import Tabs from "@mui/material/Tabs";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { AsyncContent, Badge, Button, Card, Dialog } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { claimHandoff, getHandoffs, resolveHandoff } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import type { HandoffCase, HandoffOutcome } from "@/types/api";

const OUTCOMES: Record<HandoffOutcome, string> = {
  reached_patient: "Reached the patient",
  no_answer: "No answer",
  advised_emergency_care: "Told them to get emergency care",
  not_needed: "No action needed",
};
const KIND_LABEL = { emergency: "EMERGENCY", clinical: "Clinical", technical: "Technical", other: "Other" } as const;
const REFRESH_MS = 15_000;

const ago = (iso: string) => {
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso + "Z").getTime()) / 60_000));
  return mins < 1 ? "just now" : mins < 60 ? `${mins} min ago` : mins < 1440 ? `${Math.round(mins / 60)} h ago` : `${Math.round(mins / 1440)} d ago`;
};

/** Conversations the assistant handed to a person. Emergencies first. Refreshes by itself so a new one appears within seconds. */
export function HandoffQueue() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [view, setView] = useState<"active" | "resolved">("active");
  const [closing, setClosing] = useState<HandoffCase | null>(null);
  const [outcome, setOutcome] = useState<HandoffOutcome>("reached_patient");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  const cases = useQuery({
    queryKey: queryKeys.handoffs(view),
    queryFn: ({ signal }) => getHandoffs(view, signal),
    refetchInterval: view === "active" ? REFRESH_MS : false,
    staleTime: 0,
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["handoffs"] });

  const claim = useMutation({
    mutationFn: (id: string) => claimHandoff(id),
    onSettled: refresh,
    onError: (e: Error) => setError(e.message),
    onMutate: () => setError(null),
  });
  const resolve = useMutation({
    mutationFn: () => resolveHandoff(closing!.id, { outcome, ...(note.trim() ? { note: note.trim() } : {}) }),
    onSuccess: async () => {
      await refresh();
      setClosing(null);
    },
    onError: (e: Error) => setError(e.message),
  });

  const open = (c: HandoffCase) => {
    setClosing(c);
    setOutcome("reached_patient");
    setNote("");
    setError(null);
  };
  const emergencies = (cases.data ?? []).filter((c) => c.kind === "emergency" && c.status !== "resolved").length;

  return (
    <Stack spacing={2.5}>
      <Tabs value={view} onChange={(_, v) => setView(v)} aria-label="Queue view">
        <Tab value="active" label="Waiting" />
        <Tab value="resolved" label="Closed" />
      </Tabs>
      {view === "active" && emergencies > 0 && (
        <Alert severity="error">
          {emergencies} possible emergenc{emergencies === 1 ? "y" : "ies"} waiting. Contact the patient now.
        </Alert>
      )}
      {error && !closing && <Alert severity="error">{error}</Alert>}
      <AsyncContent state={cases} empty={view === "active" ? "Nothing is waiting. New cases appear here automatically." : "No closed cases yet."} isEmpty={(rows) => rows.length === 0}>
        {(rows) => (
          <Card sx={{ p: 0 }}>
            <TableContainer>
              <Table size="small" aria-label="Handoff cases">
                <TableHead>
                  <TableRow>
                    <TableCell>Type</TableCell>
                    <TableCell>Patient</TableCell>
                    <TableCell>Why</TableCell>
                    <TableCell>Waiting</TableCell>
                    <TableCell>{view === "active" ? "Status" : "Result"}</TableCell>
                    <TableCell />
                  </TableRow>
                </TableHead>
                <TableBody>
                  {rows.map((c) => (
                    <TableRow key={c.id} hover sx={c.kind === "emergency" && c.status !== "resolved" ? { bgcolor: "error.light" } : undefined}>
                      <TableCell>
                        <Badge tone={c.kind === "emergency" ? "neutral" : "ok"}>{KIND_LABEL[c.kind]}</Badge>
                      </TableCell>
                      <TableCell>
                        <b>{c.patient_name ?? c.patient_id}</b>
                        <Typography variant="body2" color="text.secondary">
                          {c.patient_email}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        {c.reason}
                        {c.alert_count > 1 && (
                          <Typography variant="body2" color="text.secondary">
                            Reported {c.alert_count} times, last {ago(c.last_alert_at)}
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell>{ago(c.created_at)}</TableCell>
                      <TableCell>
                        {c.status === "resolved" ? (
                          <>
                            {c.outcome ? OUTCOMES[c.outcome] : "Closed"}
                            {c.note && (
                              <Typography variant="body2" color="text.secondary">
                                {c.note}
                              </Typography>
                            )}
                          </>
                        ) : c.status === "claimed" ? (
                          c.claimed_by === user?.id ? "Taken by you" : "Taken by a colleague"
                        ) : (
                          "Waiting for someone"
                        )}
                      </TableCell>
                      <TableCell align="right">
                        {c.status === "open" && (
                          <Button size="sm" onClick={() => claim.mutate(c.id)} disabled={claim.isPending}>
                            Take it
                          </Button>
                        )}
                        {c.status !== "resolved" && (c.status === "open" || c.claimed_by === user?.id || user?.role === "admin") && (
                          <Button size="sm" variant="ghost" onClick={() => open(c)}>
                            Close case
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Card>
        )}
      </AsyncContent>

      {closing && (
        <Dialog
          title="Close this case"
          onClose={() => setClosing(null)}
          actions={
            <>
              <Button variant="text" onClick={() => setClosing(null)}>
                Cancel
              </Button>
              <Button onClick={() => resolve.mutate()} disabled={resolve.isPending}>
                {resolve.isPending ? "Saving…" : "Close case"}
              </Button>
            </>
          }
        >
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}
            <Typography variant="body2" color="text.secondary">
              {closing.patient_name ?? closing.patient_id}: {closing.reason}
            </Typography>
            <TextField select label="What happened" value={outcome} onChange={(e) => setOutcome(e.target.value as HandoffOutcome)} fullWidth>
              {(Object.keys(OUTCOMES) as HandoffOutcome[]).map((o) => (
                <MenuItem key={o} value={o}>
                  {OUTCOMES[o]}
                </MenuItem>
              ))}
            </TextField>
            <TextField label="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} multiline minRows={2} fullWidth slotProps={{ htmlInput: { maxLength: 300 } }} />
          </Stack>
        </Dialog>
      )}
    </Stack>
  );
}
