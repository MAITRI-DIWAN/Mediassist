"use client";

import Alert from "@mui/material/Alert";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Dialog } from "@/components/ui";
import { addMySlot, takeLeave } from "@/lib/api";
import { formatWhen } from "@/lib/format";
import type { ScheduleRow } from "@/types/api";

/** A doctor's own availability: open a slot, or take time off. The server only ever changes the signed-in doctor's slots. */
export function DoctorTools() {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["schedule"] });
  const [start, setStart] = useState("");
  const [leaveOpen, setLeaveOpen] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [notice, setNotice] = useState<{ severity: "success" | "error" | "warning"; text: string } | null>(null);
  const [stillBooked, setStillBooked] = useState<ScheduleRow[]>([]);

  const add = useMutation({
    mutationFn: () => addMySlot(start.replace("T", " ")),
    onSuccess: async (slot) => {
      setNotice({ severity: "success", text: `Slot opened: ${formatWhen(slot.start)}.` });
      setStart("");
      await refresh();
    },
    onError: (e: Error) => setNotice({ severity: "error", text: e.message }),
  });
  const leave = useMutation({
    mutationFn: () => takeLeave(from, to),
    onSuccess: async (r) => {
      setLeaveOpen(false);
      setStillBooked(r.still_booked);
      setNotice({
        severity: r.still_booked.length ? "warning" : "success",
        text: `${r.removed_open_slots} open slot${r.removed_open_slots === 1 ? "" : "s"} removed.` + (r.still_booked.length ? " Some patients have already booked in this period (below)." : ""),
      });
      await refresh();
    },
    onError: (e: Error) => setNotice({ severity: "error", text: e.message }),
  });

  return (
    <Card>
      <Stack spacing={2}>
        <Typography variant="h6" component="h2">
          My availability
        </Typography>
        {notice && <Alert severity={notice.severity}>{notice.text}</Alert>}
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ alignItems: { sm: "center" } }}>
          <TextField label="New slot" type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} slotProps={{ inputLabel: { shrink: true }, htmlInput: { step: 900 } }} sx={{ maxWidth: 260 }} />
          <Button onClick={() => add.mutate()} disabled={!start || add.isPending}>
            Open slot
          </Button>
          <Button variant="ghost" onClick={() => setLeaveOpen(true)}>
            Take time off
          </Button>
        </Stack>
        {stillBooked.length > 0 && (
          <Alert severity="warning">
            These patients are still booked during your time off. Ask the front desk to move them:
            <ul style={{ margin: "4px 0 0" }}>
              {stillBooked.map((s) => (
                <li key={s.id}>{formatWhen(s.start)}</li>
              ))}
            </ul>
          </Alert>
        )}
      </Stack>
      {leaveOpen && (
        <Dialog
          title="Take time off"
          onClose={() => setLeaveOpen(false)}
          actions={
            <>
              <Button variant="text" onClick={() => setLeaveOpen(false)}>
                Cancel
              </Button>
              <Button onClick={() => leave.mutate()} disabled={!from || !to || leave.isPending}>
                {leave.isPending ? "Saving…" : "Remove my open slots"}
              </Button>
            </>
          }
        >
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography variant="body2" color="text.secondary">
              Your open slots in this period are removed so nobody can book them. Slots a patient already booked stay, and are listed so they can be moved.
            </Typography>
            <TextField label="From" type="date" value={from} onChange={(e) => setFrom(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
            <TextField label="To (inclusive)" type="date" value={to} onChange={(e) => setTo(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
          </Stack>
        </Dialog>
      )}
    </Card>
  );
}
