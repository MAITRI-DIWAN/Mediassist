"use client";

import Box from "@mui/material/Box";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { Button, Card } from "@/components/ui";
import { formatDay, formatTime } from "@/lib/format";
import type { Slot } from "@/types/api";

export function AppointmentCard({ appointment: a, onCancel }: { appointment: Slot; onCancel: (slot: Slot) => void }) {
  return (
    <Card>
      <Stack direction="row" sx={{ alignItems: "center", flexWrap: "wrap", gap: 2.25 }}>
        <Box sx={{ flex: "none", width: 92, textAlign: "center", bgcolor: "background.soft", color: "primary.dark", borderRadius: 1, py: 1.25, px: 0.75 }}>
          <Typography sx={{ fontWeight: 700 }}>{formatDay(a.start)}</Typography>
          <Typography variant="body2">{formatTime(a.start)}</Typography>
        </Box>
        <Box sx={{ flex: 1, minWidth: 160 }}>
          <Typography variant="h6" component="h3">
            {a.doctor}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ textTransform: "capitalize" }}>
            {a.specialty}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1}>
          <Button href={`/doctors/${a.doctor_id}`} variant="ghost" size="sm">
            Doctor
          </Button>
          <Button variant="danger" size="sm" onClick={() => onCancel(a)}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </Card>
  );
}
