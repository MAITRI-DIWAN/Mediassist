"use client";

import MuiCard from "@mui/material/Card";
import type { SxProps, Theme } from "@mui/material/styles";
import type { ReactNode } from "react";

type CardProps = {
  as?: "div" | "article" | "aside" | "section";
  sx?: SxProps<Theme>;
  children: ReactNode;
};

/** Bordered, softly shadowed surface (look comes from the theme's MuiCard override). */
export function Card({ as = "div", sx, children }: CardProps) {
  return (
    <MuiCard component={as} sx={[{ p: 2.5 }, ...(Array.isArray(sx) ? sx : [sx])]}>
      {children}
    </MuiCard>
  );
}
