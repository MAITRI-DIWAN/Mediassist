"use client";

import CalendarMonth from "@mui/icons-material/CalendarMonth";
import EventNote from "@mui/icons-material/EventNote";
import LocationOn from "@mui/icons-material/LocationOn";
import PersonSearch from "@mui/icons-material/PersonSearch";
import ReceiptLong from "@mui/icons-material/ReceiptLong";
import Card from "@mui/material/Card";
import CardActionArea from "@mui/material/CardActionArea";
import Grid from "@mui/material/Grid";
import Typography from "@mui/material/Typography";
import Link from "next/link";
import type { ReactNode } from "react";
import { Container } from "@/components/ui";

const ITEMS: { href: string; icon: ReactNode; label: string }[] = [
  { href: "/book", icon: <CalendarMonth />, label: "Book Appointment" },
  { href: "/doctors", icon: <PersonSearch />, label: "Find a Doctor" },
  { href: "/appointments", icon: <EventNote />, label: "My Appointments" },
  { href: "/packages", icon: <ReceiptLong />, label: "Health Packages" },
  { href: "/locations", icon: <LocationOn />, label: "Our Locations" },
];

/** Row of shortcut tiles that overlaps the bottom of the hero. */
export function QuickActions() {
  return (
    <Container as="section" sx={{ mt: { xs: -4, md: -5.5 }, position: "relative", zIndex: 1 }}>
      <Grid container spacing={1.5}>
        {ITEMS.map((i) => (
          <Grid key={i.href} size={{ xs: 6, sm: 4, md: "grow" }}>
            <Card sx={{ height: "100%", transition: "transform .15s", "&:hover": { transform: "translateY(-3px)" } }}>
              <CardActionArea component={Link} href={i.href} sx={{ p: 2.25, height: "100%", textAlign: "center", color: "text.primary", "&:hover": { color: "primary.main" } }}>
                <Typography component="span" sx={{ display: "block", color: "primary.main", mb: 0.5, "& svg": { fontSize: 30 } }}>
                  {i.icon}
                </Typography>
                <Typography sx={{ fontWeight: 600, color: "inherit" }}>
                  {i.label}
                </Typography>
              </CardActionArea>
            </Card>
          </Grid>
        ))}
      </Grid>
    </Container>
  );
}
