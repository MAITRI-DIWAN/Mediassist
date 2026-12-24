"use client";

import Grid from "@mui/material/Grid";
import List from "@mui/material/List";
import ListItem from "@mui/material/ListItem";
import ListItemText from "@mui/material/ListItemText";
import Typography from "@mui/material/Typography";
import { Card } from "@/components/ui";
import { PACKAGES } from "@/lib/content";

/** Health package cards (name, price, included tests). */
export function PackageList() {
  return (
    <Grid container spacing={2.5}>
      {PACKAGES.map((p) => (
        <Grid key={p.id} size={{ xs: 12, sm: 6, md: 3 }}>
          <Card as="article" sx={{ height: "100%" }}>
            <Typography variant="h5" component="h2">
              {p.name}
            </Typography>
            <Typography color="primary" sx={{ fontSize: 26, fontWeight: 800, my: 1 }}>
              {p.price}
            </Typography>
            <List dense disablePadding sx={{ listStyleType: "disc", pl: 2.5 }}>
              {p.tests.map((t) => (
                <ListItem key={t} disableGutters sx={{ display: "list-item", py: 0 }}>
                  <ListItemText primary={t} slotProps={{ primary: { variant: "body2", color: "text.secondary" } }} />
                </ListItem>
              ))}
            </List>
          </Card>
        </Grid>
      ))}
    </Grid>
  );
}
