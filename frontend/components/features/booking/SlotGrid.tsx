"use client";

import Stack from "@mui/material/Stack";
import ToggleButton from "@mui/material/ToggleButton";
import Typography from "@mui/material/Typography";
import { StateMessage } from "@/components/ui";
import { formatDay, formatTime, groupByDay } from "@/lib/format";
import type { Slot } from "@/types/api";

type SlotGridProps = {
  slots: Slot[];
  selected?: string | null;
  onPick: (slot: Slot) => void;
};

/** Open slots grouped by day. Presentational: the parent owns selection and booking. */
export function SlotGrid({ slots, selected, onPick }: SlotGridProps) {
  if (!slots.length) return <StateMessage variant="empty">No open slots right now. Please check again later.</StateMessage>;
  return (
    <Stack spacing={2}>
      {groupByDay(slots).map(([day, list]) => (
        <div key={day}>
          <Typography variant="subtitle2" color="text.secondary" sx={{ mb: 1 }}>
            {formatDay(list[0].start, true)}
          </Typography>
          <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1 }}>
            {list.map((s) => (
              <ToggleButton key={s.id} value={s.id} size="small" selected={selected === s.id} onChange={() => onPick(s)} sx={{ px: 2 }}>
                {formatTime(s.start)}
              </ToggleButton>
            ))}
          </Stack>
        </div>
      ))}
    </Stack>
  );
}
