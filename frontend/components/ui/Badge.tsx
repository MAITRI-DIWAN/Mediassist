"use client";

import Chip from "@mui/material/Chip";
import type { ReactNode } from "react";

/** Small status label. `ok` = green, `neutral` = grey. */
export function Badge({ tone = "neutral", children }: { tone?: "ok" | "neutral"; children: ReactNode }) {
  return (
    <Chip
      size="small"
      label={children}
      sx={
        tone === "ok"
          ? { bgcolor: "success.light", color: "success.main", fontWeight: 700 }
          : { bgcolor: "action.hover", color: "text.secondary", fontWeight: 700 }
      }
    />
  );
}
