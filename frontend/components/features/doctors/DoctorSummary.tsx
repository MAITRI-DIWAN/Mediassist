"use client";

import LocationOn from "@mui/icons-material/LocationOn";
import Translate from "@mui/icons-material/Translate";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import type { ReactNode } from "react";
import { Avatar, Card } from "@/components/ui";
import type { Doctor } from "@/types/api";

function Line({ icon, children }: { icon?: ReactNode; children: ReactNode }) {
  return (
    <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", color: "text.secondary" }}>
      {icon}
      <Typography variant="body2" color="inherit">
        {children}
      </Typography>
    </Stack>
  );
}

export function DoctorSummary({ doctor: d }: { doctor: Doctor }) {
  return (
    <Card as="aside">
      <Stack spacing={0.5}>
        <Avatar name={d.name} size="lg" />
        <Typography variant="h5" component="h1" sx={{ pt: 1 }}>
          {d.name}
        </Typography>
        <Typography color="primary" sx={{ fontWeight: 600 }}>
          {d.specialty_name}
        </Typography>
        <Line>{d.qualification}</Line>
        <Line>{d.experience_years} years of experience</Line>
        <Line icon={<LocationOn fontSize="small" />}>{d.location}</Line>
        <Line icon={<Translate fontSize="small" />}>{d.languages.join(", ")}</Line>
        <Typography sx={{ pt: 1 }}>{d.bio}</Typography>
      </Stack>
    </Card>
  );
}
