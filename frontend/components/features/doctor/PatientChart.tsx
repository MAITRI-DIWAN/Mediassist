"use client";

import Alert from "@mui/material/Alert";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RecordsTables } from "@/components/features/records/RecordsView";
import { AsyncContent, Button, Card } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { addVisitNote, getPatientRecords } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";

/** A patient's records for a doctor who has an appointment with them, plus a short visit note. Access is decided by the server. */
export function PatientChart({ patientId }: { patientId: string }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const key = queryKeys.patientChart(user?.id, patientId);
  const chart = useQuery({ queryKey: key, queryFn: ({ signal }) => getPatientRecords(patientId, signal), enabled: !!user, staleTime: 0, retry: false });
  const [summary, setSummary] = useState("");
  const [msg, setMsg] = useState<{ severity: "success" | "error"; text: string } | null>(null);

  const save = useMutation({
    mutationFn: () => addVisitNote(patientId, summary.trim()),
    onSuccess: async () => {
      setSummary("");
      setMsg({ severity: "success", text: "Visit note saved. The patient can see it in their records." });
      await queryClient.invalidateQueries({ queryKey: key });
    },
    onError: (e: Error) => setMsg({ severity: "error", text: e.message }),
  });

  return (
    <Stack spacing={2.5}>
      <AsyncContent state={chart}>
        {(r) => (
          <>
            <Card>
              <Stack spacing={1.5}>
                <Typography variant="h6" component="h2">
                  Add a visit note
                </Typography>
                {msg && <Alert severity={msg.severity}>{msg.text}</Alert>}
                <TextField
                  label="What happened and what is next"
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  multiline
                  minRows={2}
                  fullWidth
                  helperText={`${summary.length}/400. This is shown to the patient, signed with your name.`}
                  slotProps={{ htmlInput: { maxLength: 400 } }}
                />
                <Stack direction="row">
                  <Button onClick={() => save.mutate()} disabled={summary.trim().length < 3 || save.isPending}>
                    {save.isPending ? "Saving…" : "Save note"}
                  </Button>
                </Stack>
              </Stack>
            </Card>
            <RecordsTables r={r} />
          </>
        )}
      </AsyncContent>
    </Stack>
  );
}
