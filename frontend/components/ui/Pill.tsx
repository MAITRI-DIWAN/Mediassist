"use client";

import Chip from "@mui/material/Chip";
import type { ReactNode } from "react";

/** Toggle-style choice chip (speciality / doctor pickers). */
export function Pill({ active = false, onClick, children }: { active?: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <Chip
      clickable
      label={children}
      onClick={onClick}
      aria-pressed={active}
      color={active ? "primary" : "default"}
      variant={active ? "filled" : "outlined"}
      sx={{ height: 38, px: 0.5, fontWeight: active ? 700 : 500, bgcolor: active ? undefined : "background.paper" }}
    />
  );
}
