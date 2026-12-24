"use client";

import Grid from "@mui/material/Grid";
import Typography from "@mui/material/Typography";
import { Badge, Button, Card } from "@/components/ui";
import { AGENTS } from "@/lib/content";
import { openAssistant } from "@/lib/events";

export function AgentsSection() {
  return (
    <Grid container spacing={2.5}>
      {AGENTS.map((a) => (
        <Grid key={a.name} size={{ xs: 12, sm: 6, md: 4 }}>
          <Card sx={{ height: "100%" }}>
            <Badge tone={a.live ? "ok" : "neutral"}>{a.live ? "Live" : "Coming soon"}</Badge>
            <Typography variant="h6" component="h3" sx={{ mt: 1.25, mb: 0.5 }}>
              {a.name}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {a.does}
            </Typography>
            {a.live && a.prompt && (
              <Button variant="text" size="sm" onClick={() => openAssistant(a.prompt)} sx={{ mt: 1, px: 0, textAlign: "left", justifyContent: "flex-start" }}>
                Try it: “{a.prompt}” →
              </Button>
            )}
          </Card>
        </Grid>
      ))}
    </Grid>
  );
}
