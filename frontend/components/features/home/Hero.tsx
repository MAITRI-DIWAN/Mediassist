"use client";

import AutoAwesome from "@mui/icons-material/AutoAwesome";
import CalendarMonth from "@mui/icons-material/CalendarMonth";
import Emergency from "@mui/icons-material/Emergency";
import MedicalServices from "@mui/icons-material/MedicalServices";
import Search from "@mui/icons-material/Search";
import Box from "@mui/material/Box";
import Chip from "@mui/material/Chip";
import Grid from "@mui/material/Grid";
import InputAdornment from "@mui/material/InputAdornment";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button, Card, Container, HeroBand } from "@/components/ui";
import { openAssistant } from "@/lib/events";

const HIGHLIGHTS: { icon: ReactNode; title: string; text: string }[] = [
  { icon: <MedicalServices />, title: "Triage", text: "“Is this urgent?”" },
  { icon: <CalendarMonth />, title: "Booking", text: "Slots confirmed in a tap" },
  { icon: <Emergency />, title: "Emergencies", text: "Escalated to a human instantly" },
];

export function Hero() {
  const router = useRouter();
  const [q, setQ] = useState("");

  return (
    <HeroBand sx={{ pt: { xs: 6, md: 8 }, pb: { xs: 9, md: 11 }, borderBottom: 0 }}>
      <Container>
        <Grid container spacing={5} sx={{ alignItems: "center" }}>
          <Grid size={{ xs: 12, md: 7 }}>
            <Chip label="Care, with an AI team behind it" size="small" sx={{ bgcolor: "background.soft", color: "primary.dark", mb: 2 }} />
            <Typography variant="h1" component="h1" sx={{ mb: 2 }}>
              Find the right doctor and book in minutes.
            </Typography>
            <Typography color="text.secondary" sx={{ fontSize: 18, maxWidth: "56ch" }}>
              Search specialists, check real availability, and let our AI assistants handle the back-and-forth: symptom
              checks, bookings and reschedules, any time of day.
            </Typography>

            <Box
              component="form"
              onSubmit={(e) => {
                e.preventDefault();
                router.push(`/doctors${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`);
              }}
              sx={{ mt: 3, mb: 2, maxWidth: 620 }}
            >
              <TextField
                fullWidth
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search doctor, speciality or condition (e.g. migraine)"
                slotProps={{
                  htmlInput: { "aria-label": "Search doctors" },
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <Search color="action" />
                      </InputAdornment>
                    ),
                    endAdornment: (
                      <InputAdornment position="end">
                        <Button type="submit">Search</Button>
                      </InputAdornment>
                    ),
                    sx: { pr: 0.75, boxShadow: 2 },
                  },
                }}
              />
            </Box>

            <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1.25 }}>
              <Button href="/book" startIcon={<CalendarMonth />}>
                Book Appointment
              </Button>
              <Button variant="ghost" startIcon={<AutoAwesome />} onClick={() => openAssistant()}>
                Talk to the AI assistant
              </Button>
            </Stack>
          </Grid>

          <Grid size={{ xs: 12, md: 5 }} sx={{ display: { xs: "none", md: "block" } }}>
            <Card sx={{ p: 2.25, borderRadius: 2 }}>
              <Stack spacing={1.5} aria-hidden>
                {HIGHLIGHTS.map((h) => (
                  <Stack key={h.title} direction="row" spacing={2} sx={{ alignItems: "center", bgcolor: "background.soft", p: 1.75, borderRadius: 1 }}>
                    <Box sx={{ color: "primary.main", display: "flex" }}>{h.icon}</Box>
                    <Box>
                      <Typography sx={{ fontWeight: 700 }}>{h.title}</Typography>
                      <Typography variant="body2" color="text.secondary">
                        {h.text}
                      </Typography>
                    </Box>
                  </Stack>
                ))}
              </Stack>
            </Card>
          </Grid>
        </Grid>
      </Container>
    </HeroBand>
  );
}
