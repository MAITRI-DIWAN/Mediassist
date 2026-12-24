"use client";

import Grid from "@mui/material/Grid";
import { DoctorCard } from "@/components/features/doctors/DoctorCard";
import type { Doctor } from "@/types/api";

export function DoctorGrid({ doctors }: { doctors: Doctor[] }) {
  return (
    <Grid container spacing={2.5}>
      {doctors.map((d) => (
        <Grid key={d.id} size={{ xs: 12, md: 6, lg: 4 }}>
          <DoctorCard doctor={d} />
        </Grid>
      ))}
    </Grid>
  );
}
