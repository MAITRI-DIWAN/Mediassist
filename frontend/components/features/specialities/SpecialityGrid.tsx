"use client";

import Grid from "@mui/material/Grid";
import { SpecialityCard } from "@/components/features/specialities/SpecialityCard";
import { AsyncContent } from "@/components/ui";
import { useSpecialties } from "@/hooks/queries";

export function SpecialityGrid({ limit }: { limit?: number }) {
  const specialities = useSpecialties();
  return (
    <AsyncContent state={specialities}>
      {(items) => (
        <Grid container spacing={2.5}>
          {items.slice(0, limit).map((s) => (
            <Grid key={s.key} size={{ xs: 12, sm: 6, md: 4 }}>
              <SpecialityCard speciality={s} />
            </Grid>
          ))}
        </Grid>
      )}
    </AsyncContent>
  );
}
