"use client";

import Box from "@mui/material/Box";
import Divider from "@mui/material/Divider";
import Grid from "@mui/material/Grid";
import MuiLink from "@mui/material/Link";
import Typography from "@mui/material/Typography";
import { alpha } from "@mui/material/styles";
import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/layout/Logo";
import { Container } from "@/components/ui";
import { EMERGENCY_NUMBER } from "@/lib/content";

function Column({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <Typography component="h4" variant="subtitle1" sx={{ color: "common.white", mb: 1 }}>
        {title}
      </Typography>
      {children}
    </>
  );
}

function FootLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <MuiLink component={Link} href={href} underline="hover" color="inherit" sx={{ display: "block", py: 0.4 }}>
      {children}
    </MuiLink>
  );
}

export function Footer() {
  return (
    <Box component="footer" sx={{ bgcolor: "navy.dark", color: "navy.contrastText", mt: 5, pt: 5.5 }}>
      <Container>
        <Grid container spacing={4}>
          <Grid size={{ xs: 12, md: 5 }}>
            <Logo light />
            <Typography variant="body2" sx={{ color: "navy.light", mt: 1.5, maxWidth: 360 }}>
              AI-assisted hospital services: find the right doctor, book in minutes, and get help any time.
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2.5 }}>
            <Column title="Patients">
              <FootLink href="/doctors">Find a Doctor</FootLink>
              <FootLink href="/book">Book Appointment</FootLink>
              <FootLink href="/appointments">My Appointments</FootLink>
              <FootLink href="/packages">Health Packages</FootLink>
            </Column>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Column title="Hospital">
              <FootLink href="/specialities">Specialities</FootLink>
              <FootLink href="/locations">Locations</FootLink>
            </Column>
          </Grid>
          <Grid size={{ xs: 12, md: 2.5 }}>
            <Column title="Emergency">
              <MuiLink href={`tel:${EMERGENCY_NUMBER}`} underline="none" sx={{ display: "block", color: "common.white", fontSize: 32, fontWeight: 800 }}>
                {EMERGENCY_NUMBER}
              </MuiLink>
              <Typography variant="body2" sx={{ color: "navy.light" }}>
                Open 24x7 at the Riverfront Campus.
              </Typography>
            </Column>
          </Grid>
        </Grid>

        <Divider sx={{ mt: 4, borderColor: (t) => alpha(t.palette.common.white, 0.12) }} />
        <Typography variant="caption" component="p" sx={{ color: "navy.light", py: 2.5, m: 0 }}>
          MediAssist Hospitals is a fictional demo brand with synthetic data. Nothing here is medical advice. The AI
          assistant does not diagnose or prescribe; in an emergency call {EMERGENCY_NUMBER}.
        </Typography>
      </Container>
    </Box>
  );
}
