"use client";

import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Stack from "@mui/material/Stack";
import type { ReactNode } from "react";

type Variant = "loading" | "error" | "empty";

/** Loading / error / empty placeholder used wherever async data is shown. */
export function StateMessage({ variant, children }: { variant: Variant; children?: ReactNode }) {
  if (variant === "error") {
    return <Alert severity="error">{children}</Alert>; // MUI Alert already has role="alert"
  }
  return (
    <Box
      sx={{
        p: 3.5,
        textAlign: "center",
        color: "text.secondary",
        bgcolor: "background.paper",
        border: "1px dashed",
        borderColor: "divider",
        borderRadius: 1.15,
      }}
    >
      {variant === "loading" ? (
        <Stack direction="row" spacing={1.5} role="status" sx={{ justifyContent: "center", alignItems: "center" }}>
          <CircularProgress size={18} />
          <span>{children ?? "Loading…"}</span>
        </Stack>
      ) : (
        children
      )}
    </Box>
  );
}
