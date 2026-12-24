"use client";

import Alert from "@mui/material/Alert";
import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import TextField from "@mui/material/TextField";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { DoctorTools } from "@/components/features/doctor/DoctorTools";
import { AsyncContent, Badge, Button, Card } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import {
  getDoctorSchedule,
  getStaffAppointments,
  removeMySlot,
} from "@/lib/api";
import { formatDay, formatTime } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";

/**
 * Two screens on one table: a doctor's own day (open and booked slots) and the front desk's list of bookings.
 * The server decides whose data is returned; this screen only asks.
 */
export function ScheduleView({ kind }: { kind: "doctor" | "staff" }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [date, setDate] = useState("");
  const [removeError, setRemoveError] = useState<string | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => removeMySlot(id),
    onMutate: () => setRemoveError(null),
    onError: (e: Error) => setRemoveError(e.message),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["schedule"] }),
  });
  const query = useQuery({
    queryKey: queryKeys.schedule(kind, user?.id, date),
    queryFn: ({ signal }) =>
      kind === "doctor"
        ? getDoctorSchedule(date || undefined, signal)
        : getStaffAppointments(date || undefined, signal),
    enabled: !!user,
    staleTime: 0,
  });

  return (
    <Stack spacing={2.5}>
      {kind === "doctor" && <DoctorTools />}
      {removeError && <Alert severity="error">{removeError}</Alert>}
      <TextField
        label="Day"
        type="date"
        value={date}
        onChange={(e) => setDate(e.target.value)}
        helperText={
          date
            ? "Showing one day. Clear to see everything."
            : "Showing everything."
        }
        slotProps={{ inputLabel: { shrink: true } }}
        sx={{ maxWidth: 240 }}
      />
      <AsyncContent
        state={query}
        empty={
          kind === "doctor"
            ? "No slots for this day."
            : "No bookings for this day."
        }
        isEmpty={(rows) => rows.length === 0}
      >
        {(rows) => (
          <Card sx={{ p: 0 }}>
            <TableContainer>
              <Table
                size="small"
                aria-label={kind === "doctor" ? "My schedule" : "Bookings"}
              >
                <TableHead>
                  <TableRow>
                    <TableCell>Day</TableCell>
                    <TableCell>Time</TableCell>
                    {kind === "staff" && <TableCell>Doctor</TableCell>}
                    <TableCell>Patient</TableCell>
                    <TableCell>Status</TableCell>
                    {kind === "doctor" && <TableCell />}
                  </TableRow>
                </TableHead>
                <TableBody>
                  {rows.map((r) => (
                    <TableRow key={r.id} hover>
                      <TableCell>{formatDay(r.start)}</TableCell>
                      <TableCell>{formatTime(r.start)}</TableCell>
                      {kind === "staff" && <TableCell>{r.doctor}</TableCell>}
                      <TableCell>
                        {r.booked && kind === "doctor" && r.patient_id ? (
                          <Link
                            href={`/doctor/patients/${encodeURIComponent(r.patient_id)}`}
                          >
                            {r.patient_name ?? r.patient_id}
                          </Link>
                        ) : r.booked ? (
                          (r.patient_name ?? r.patient_id)
                        ) : (
                          "—"
                        )}
                      </TableCell>
                      <TableCell>
                        <Badge tone={r.booked ? "ok" : "neutral"}>
                          {r.booked ? "Booked" : "Open"}
                        </Badge>
                      </TableCell>
                      {kind === "doctor" && (
                        <TableCell align="right">
                          {!r.booked && (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => remove.mutate(r.id)}
                              disabled={remove.isPending}
                            >
                              Remove
                            </Button>
                          )}
                        </TableCell>
                      )}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Card>
        )}
      </AsyncContent>
    </Stack>
  );
}
