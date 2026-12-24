"use client";

import LocationOn from "@mui/icons-material/LocationOn";
import Grid from "@mui/material/Grid";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { Card } from "@/components/ui";
import { LOCATIONS } from "@/lib/content";

export function LocationsTeaser() {
  return (
    <Grid container spacing={2.5}>
      {LOCATIONS.map((l) => (
        <Grid key={l.id} size={{ xs: 12, sm: 6, md: 4 }}>
          <Card sx={{ height: "100%" }}>
            <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", mb: 0.75 }}>
              <LocationOn color="primary" />
              <Typography variant="h6" component="h3">
                {l.name}
              </Typography>
            </Stack>
            <Typography variant="body2" color="text.secondary">
              {l.address}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {l.services.slice(0, 3).join(" · ")}
            </Typography>
          </Card>
        </Grid>
      ))}
    </Grid>
  );
}
