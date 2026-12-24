"use client";

import MuiContainer from "@mui/material/Container";
import type { SxProps, Theme } from "@mui/material/styles";
import type { ReactNode } from "react";

type ContainerProps = {
  as?: "div" | "section" | "nav";
  sx?: SxProps<Theme>;
  children: ReactNode;
};

/** Centered page-width column with responsive gutters. */
export function Container({ as = "div", sx, children }: ContainerProps) {
  return (
    <MuiContainer component={as} maxWidth="lg" sx={sx}>
      {children}
    </MuiContainer>
  );
}
