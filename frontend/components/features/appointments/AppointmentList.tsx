"use client";

import Stack from "@mui/material/Stack";
import { AppointmentCard } from "@/components/features/appointments/AppointmentCard";
import type { Slot } from "@/types/api";

export function AppointmentList({ items, onCancel }: { items: Slot[]; onCancel: (slot: Slot) => void }) {
  return (
    <Stack spacing={1.5} sx={{ mt: 1.5 }}>
      {items.map((a) => (
        <AppointmentCard key={a.id} appointment={a} onCancel={onCancel} />
      ))}
    </Stack>
  );
}
