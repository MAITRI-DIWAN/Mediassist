"use client";

import MuiButton from "@mui/material/Button";
import type { SxProps, Theme } from "@mui/material/styles";
import Link from "next/link";
import type { MouseEventHandler, ReactNode } from "react";

type Variant = "primary" | "ghost" | "danger" | "text";

type Common = {
  variant?: Variant;
  size?: "sm" | "md";
  children: ReactNode;
  startIcon?: ReactNode;
  endIcon?: ReactNode;
  fullWidth?: boolean;
  disabled?: boolean;
  sx?: SxProps<Theme>;
  "aria-label"?: string;
  onClick?: MouseEventHandler<HTMLElement>;
};

type AsLink = Common & { href: string; type?: undefined };
type AsButton = Common & { href?: undefined; type?: "button" | "submit" | "reset" };

export type ButtonProps = AsLink | AsButton;

const ghostSx: SxProps<Theme> = {
  borderColor: "divider",
  color: "primary.dark",
  bgcolor: "background.paper",
  "&:hover": { bgcolor: "background.soft", borderColor: "primary.main" },
};

const VARIANTS = {
  primary: { variant: "contained", color: "primary" },
  ghost: { variant: "outlined", color: "primary", sx: ghostSx },
  danger: { variant: "outlined", color: "error" },
  text: { variant: "text", color: "primary" },
} as const;

/** A button, or a Next.js link styled as one when `href` is given. Buttons default to type="button". */
export function Button({ variant = "primary", size = "md", sx, ...rest }: ButtonProps) {
  const v = VARIANTS[variant];
  const merged = [("sx" in v ? v.sx : undefined) ?? {}, ...(Array.isArray(sx) ? sx : [sx])] as SxProps<Theme>;
  const common = { variant: v.variant, color: v.color, size: size === "sm" ? "small" : "medium", sx: merged } as const;

  if (rest.href !== undefined) {
    const { href, type: _t, ...props } = rest;
    return <MuiButton component={Link} href={href} {...common} {...props} />;
  }
  const { href: _h, type = "button", ...props } = rest;
  return <MuiButton type={type} {...common} {...props} />;
}
