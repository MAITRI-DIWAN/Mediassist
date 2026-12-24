"use client";

import ArrowForward from "@mui/icons-material/ArrowForward";
import Box from "@mui/material/Box";
import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import type { ReactNode } from "react";
import { Container } from "./Container";

type SectionProps = {
  title?: string;
  sub?: string;
  /** Adds a "View all" link in the header. */
  href?: string;
  tone?: "alt";
  children: ReactNode;
};

/** Page section: vertical rhythm + container, with an optional heading row. */
export function Section({ title, sub, href, tone, children }: SectionProps) {
  return (
    <Box
      component="section"
      sx={{
        py: 7,
        ...(tone === "alt" && { bgcolor: "background.paper", borderTop: 1, borderBottom: 1, borderColor: "divider" }),
      }}
    >
      <Container>
        {title && (
          <Stack direction="row" sx={{ justifyContent: "space-between", alignItems: "flex-end", gap: 1.5, mb: 3 }}>
            <Box>
              <Typography variant="h2" sx={{ fontSize: { xs: "1.5rem", sm: "1.75rem" } }}>
                {title}
              </Typography>
              {sub && (
                <Typography color="text.secondary" sx={{ mt: 0.5 }}>
                  {sub}
                </Typography>
              )}
            </Box>
            {href && (
              <MuiLink component={Link} href={href} underline="hover" sx={{ fontWeight: 600, display: "inline-flex", alignItems: "center", gap: 0.5, whiteSpace: "nowrap" }}>
                View all <ArrowForward fontSize="small" />
              </MuiLink>
            )}
          </Stack>
        )}
        {children}
      </Container>
    </Box>
  );
}
