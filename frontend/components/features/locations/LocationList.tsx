"use client";

import LocationOn from "@mui/icons-material/LocationOn";
import Phone from "@mui/icons-material/Phone";
import Grid from "@mui/material/Grid";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { Card, TagList } from "@/components/ui";
import { LOCATIONS } from "@/lib/content";

/** Full campus cards (address, phone, services). */
export function LocationList() {
  return (
    <Grid container spacing={2.5}>
      {LOCATIONS.map((l) => (
        <Grid key={l.id} size={{ xs: 12, sm: 6, md: 4 }}>
          <Card as="article" sx={{ height: "100%" }}>
            <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", mb: 1 }}>
              <LocationOn color="primary" />
              <Typography variant="h5" component="h2">
                {l.name}
              </Typography>
            </Stack>
            <Typography variant="body2" color="text.secondary">
              {l.address}
            </Typography>
            <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", color: "text.secondary", mt: 0.5 }}>
              <Phone fontSize="inherit" />
              <Typography variant="body2" color="inherit">
                {l.phone}
              </Typography>
            </Stack>
            <TagList items={l.services} />
          </Card>
        </Grid>
      ))}
    </Grid>
  );
}
