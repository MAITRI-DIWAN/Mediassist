"use client";

import MuiLink from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import { Avatar, Badge, Button, Card } from "@/components/ui";
import { formatDay, formatTime } from "@/lib/format";
import type { Doctor } from "@/types/api";

function Meta({ children }: { children: React.ReactNode }) {
  return (
    <Typography variant="body2" color="text.secondary">
      {children}
    </Typography>
  );
}

export function DoctorCard({ doctor: d }: { doctor: Doctor }) {
  return (
    <Card as="article" sx={{ height: "100%" }}>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2} sx={{ height: "100%" }}>
        <Avatar name={d.name} />
        <Stack sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="h6" component="h3">
            <MuiLink component={Link} href={`/doctors/${d.id}`} underline="hover" color="text.primary">
              {d.name}
            </MuiLink>
          </Typography>
          <Typography color="primary" sx={{ fontWeight: 600, mb: 0.5 }}>
            {d.specialty_name}
          </Typography>
          <Meta>{d.qualification}</Meta>
          <Meta>
            {d.experience_years} yrs experience · {d.location}
          </Meta>
          <Meta>Speaks {d.languages.join(", ")}</Meta>
          <Stack direction="row" sx={{ justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 1, mt: "auto", pt: 1.25 }}>
            {d.next_available ? (
              <Badge tone="ok">
                Next: {formatDay(d.next_available.start)}, {formatTime(d.next_available.start)}
              </Badge>
            ) : (
              <Badge>No open slots</Badge>
            )}
            <Button href={`/doctors/${d.id}`} size="sm">
              Book
            </Button>
          </Stack>
        </Stack>
      </Stack>
    </Card>
  );
}
