"use client";

import ArrowBack from "@mui/icons-material/ArrowBack";
import Grid from "@mui/material/Grid";
import Typography from "@mui/material/Typography";
import { useParams } from "next/navigation";
import { useState } from "react";
import { BookingDialog } from "@/components/features/booking/BookingDialog";
import { SlotGrid } from "@/components/features/booking/SlotGrid";
import { DoctorSummary } from "@/components/features/doctors/DoctorSummary";
import { AsyncContent, Button, Card, Section } from "@/components/ui";
import { useDoctor } from "@/hooks/queries";
import type { Slot } from "@/types/api";

/** Doctor page container: profile + bookable slots. Slots refresh automatically after any booking change. */
export function DoctorProfile() {
  const { id } = useParams<{ id: string }>();
  const doctor = useDoctor(id);
  const [pick, setPick] = useState<Slot | null>(null);

  return (
    <Section>
      <AsyncContent state={doctor}>
        {(doc) => (
          <Grid container spacing={2.5} sx={{ alignItems: "flex-start" }}>
            <Grid size={{ xs: 12, md: 4 }}>
              <DoctorSummary doctor={doc} />
            </Grid>
            <Grid size={{ xs: 12, md: 8 }}>
              <Card>
                <Typography variant="h5" component="h2" sx={{ mb: 2 }}>
                  Choose a time
                </Typography>
                <SlotGrid slots={doc.slots} selected={pick?.id} onPick={setPick} />
              </Card>
            </Grid>
          </Grid>
        )}
      </AsyncContent>
      {doctor.error && (
        <Button href="/doctors" variant="text" startIcon={<ArrowBack />} sx={{ mt: 1.5 }}>
          All doctors
        </Button>
      )}
      {pick && <BookingDialog slot={pick} onClose={() => setPick(null)} />}
    </Section>
  );
}
