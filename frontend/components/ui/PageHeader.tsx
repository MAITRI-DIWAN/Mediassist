"use client";

import Typography from "@mui/material/Typography";
import { Container } from "./Container";
import { HeroBand } from "./HeroBand";

export function PageHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <HeroBand sx={{ py: 4.5 }}>
      <Container>
        <Typography variant="h1" component="h1" sx={{ fontSize: "2rem" }}>
          {title}
        </Typography>
        {subtitle && (
          <Typography color="text.secondary" sx={{ mt: 0.75 }}>
            {subtitle}
          </Typography>
        )}
      </Container>
    </HeroBand>
  );
}
