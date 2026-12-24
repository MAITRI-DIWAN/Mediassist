"use client";

import Box from "@mui/material/Box";
import Card from "@mui/material/Card";
import CardActionArea from "@mui/material/CardActionArea";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import type { Specialty } from "@/types/api";

export function SpecialityCard({ speciality: s }: { speciality: Specialty }) {
  return (
    <Card sx={{ height: "100%", transition: "transform .15s", "&:hover": { transform: "translateY(-3px)", borderColor: "primary.main" } }}>
      <CardActionArea component={Link} href={`/doctors?specialty=${s.key}`} sx={{ p: 2.5, height: "100%" }}>
        <Box sx={{ display: "grid", placeItems: "center", width: 52, height: 52, borderRadius: 1.2, bgcolor: "background.soft", fontSize: 26, mb: 1.5 }}>
          {s.icon}
        </Box>
        <Typography variant="h6" component="h3" sx={{ mb: 0.5 }}>
          {s.name}
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
          {s.description}
        </Typography>
        <Typography variant="caption" color="primary" sx={{ fontWeight: 600 }}>
          {s.doctor_count} specialist{s.doctor_count === 1 ? "" : "s"} →
        </Typography>
      </CardActionArea>
    </Card>
  );
}
