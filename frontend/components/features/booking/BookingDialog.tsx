"use client";

import CheckCircle from "@mui/icons-material/CheckCircle";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Button, ConfirmDialog, Dialog } from "@/components/ui";
import { useBookSlot } from "@/hooks/queries";
import { useAuth } from "@/hooks/useAuth";
import { loginHref, registerHref } from "@/lib/safeRedirect";
import { formatWhen } from "@/lib/format";
import type { Slot } from "@/types/api";

/** Confirm-then-book dialog. The booking mutation refreshes appointments and slot lists everywhere. */
export function BookingDialog({ slot, onClose }: { slot: Slot; onClose: () => void }) {
  const { user, loading } = useAuth();
  const path = usePathname();
  const book = useBookSlot();
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm() {
    setError(null);
    try {
      await book.mutateAsync(slot.id);
      setDone(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (!loading && (!user || user.role !== "patient")) {
    return (
      <Dialog
        title={user ? "Patient accounts only" : "Sign in to book"}
        onClose={onClose}
        actions={
          user ? (
            <Button variant="ghost" onClick={onClose}>
              Close
            </Button>
          ) : (
            <>
              <Button href={loginHref(path)} onClick={onClose}>
                Sign in
              </Button>
              <Button href={registerHref(path)} variant="ghost" onClick={onClose}>
                Create account
              </Button>
            </>
          )
        }
      >
        <Typography>
          {user
            ? `You are signed in as ${user.role}. Booking is available to patient accounts.`
            : `Create a free account or sign in to book ${slot.doctor} on ${formatWhen(slot.start)}.`}
        </Typography>
      </Dialog>
    );
  }

  if (done) {
    return (
      <Dialog
        title="Appointment booked"
        icon={<CheckCircle color="success" />}
        onClose={onClose}
        actions={
          <>
            <Button href="/appointments" onClick={onClose}>
              View my appointments
            </Button>
            <Button variant="ghost" onClick={onClose}>
              Close
            </Button>
          </>
        }
      >
        <Typography>
          {slot.doctor}, {formatWhen(slot.start)}.
        </Typography>
      </Dialog>
    );
  }

  return (
    <ConfirmDialog
      title="Confirm your appointment"
      confirmLabel="Confirm booking"
      busyLabel="Booking…"
      busy={book.isPending}
      confirmDisabled={!user}
      error={error}
      onConfirm={confirm}
      onCancel={onClose}
    >
      <Box component="dl" sx={{ display: "grid", gridTemplateColumns: "90px 1fr", gap: "8px 12px", m: 0 }}>
        <Typography component="dt" color="text.secondary">Doctor</Typography>
        <Typography component="dd" sx={{ fontWeight: 600, m: 0 }}>{slot.doctor}</Typography>
        <Typography component="dt" color="text.secondary">When</Typography>
        <Typography component="dd" sx={{ fontWeight: 600, m: 0 }}>{formatWhen(slot.start)}</Typography>
        <Typography component="dt" color="text.secondary">Patient</Typography>
        <Typography component="dd" sx={{ fontWeight: 600, m: 0 }}>{user?.name}</Typography>
      </Box>
    </ConfirmDialog>
  );
}
