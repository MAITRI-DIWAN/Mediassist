"use client";

import Box from "@mui/material/Box";
import MuiLink from "@mui/material/Link";
import SvgIcon from "@mui/material/SvgIcon";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import { BRAND } from "@/lib/content";

/** Brand mark + wordmark. `light` = for dark backgrounds (footer). */
export function Logo({ light = false }: { light?: boolean }) {
  return (
    <MuiLink
      component={Link}
      href="/"
      underline="none"
      aria-label={`${BRAND} home`}
      sx={{ display: "inline-flex", alignItems: "center", gap: 1.25, color: light ? "common.white" : "primary.main" }}
    >
      <SvgIcon viewBox="0 0 34 34" aria-hidden sx={{ fontSize: 34 }}>
        <rect width="34" height="34" rx="9" fill="currentColor" opacity=".14" />
        <path d="M14 7h6v7h7v6h-7v7h-6v-7H7v-6h7z" fill="currentColor" />
      </SvgIcon>
      <Box>
        <Typography component="span" sx={{ display: "block", fontWeight: 800, fontSize: 20, letterSpacing: "-0.02em", lineHeight: 1.1, color: "inherit" }}>
          MediAssist
        </Typography>
        <Typography
          component="span"
          sx={{ display: "block", fontWeight: 600, fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", lineHeight: 1.2, color: light ? "navy.light" : "text.secondary" }}
        >
          Hospitals
        </Typography>
      </Box>
    </MuiLink>
  );
}
