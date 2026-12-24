"use client";

import MuiDialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import { useId, type ReactNode } from "react";

type DialogProps = {
  title: string;
  /** Optional icon shown before the title. */
  icon?: ReactNode;
  onClose: () => void;
  /** Buttons rendered in the footer. */
  actions?: ReactNode;
  children: ReactNode;
};

/**
 * Modal dialog built on MUI: closes on Escape or backdrop click, traps focus while open and
 * restores it to the opener on close (all handled by MUI's Modal).
 */
export function Dialog({ title, icon, onClose, actions, children }: DialogProps) {
  const titleId = useId();
  return (
    <MuiDialog open onClose={onClose} fullWidth maxWidth="xs" aria-labelledby={titleId}>
      <DialogTitle id={titleId} sx={{ display: "flex", alignItems: "center", gap: 1 }}>
        {icon}
        {title}
      </DialogTitle>
      <DialogContent>{children}</DialogContent>
      {actions && <DialogActions sx={{ px: 3, pb: 2.5, justifyContent: "flex-start", gap: 1 }}>{actions}</DialogActions>}
    </MuiDialog>
  );
}
