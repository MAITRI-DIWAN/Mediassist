"use client";

import MuiLink from "@mui/material/Link";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import { useState } from "react";
import { AppointmentList } from "@/components/features/appointments/AppointmentList";
import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { AsyncContent, ConfirmDialog, StateMessage } from "@/components/ui";
import { useCancelAppointment, useMyAppointments } from "@/hooks/queries";
import { useAuth } from "@/hooks/useAuth";
import { formatDay, formatTime } from "@/lib/format";
import type { Slot } from "@/types/api";

/** "My appointments": patients only. Cancelling (here or via the AI assistant) refreshes the list through the query cache. */
export function AppointmentsView() {
  return (
    <RequireAuth roles={["patient"]}>
      <AppointmentsContent />
    </RequireAuth>
  );
}

function AppointmentsContent() {
  const { user } = useAuth();
  const appointments = useMyAppointments();
  const cancel = useCancelAppointment();

  const [cancelling, setCancelling] = useState<Slot | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function doCancel() {
    if (!cancelling) return;
    try {
      await cancel.mutateAsync(cancelling.id);
    } catch (e) {
      setActionError((e as Error).message);
    } finally {
      setCancelling(null);
    }
  }

  return (
    <>
      <Typography color="text.secondary">
        Signed in as <b>{user?.name}</b>
      </Typography>
      {actionError && <StateMessage variant="error">{actionError}</StateMessage>}
      <AsyncContent
        state={appointments}
        isEmpty={(items) => items.length === 0}
        empty={
          <>
            You have no upcoming appointments.{" "}
            <MuiLink component={Link} href="/book" underline="hover" sx={{ fontWeight: 600 }}>
              Book one →
            </MuiLink>
          </>
        }
      >
        {(items) => <AppointmentList items={items} onCancel={(s) => { setActionError(null); setCancelling(s); }} />}
      </AsyncContent>

      {cancelling && (
        <ConfirmDialog
          title="Cancel this appointment?"
          tone="danger"
          confirmLabel="Yes, cancel it"
          busyLabel="Cancelling…"
          cancelLabel="Keep it"
          busy={cancel.isPending}
          onConfirm={doCancel}
          onCancel={() => setCancelling(null)}
        >
          <Typography>
            {cancelling.doctor}, {formatDay(cancelling.start, true)} at {formatTime(cancelling.start)}.
          </Typography>
        </ConfirmDialog>
      )}
    </>
  );
}
