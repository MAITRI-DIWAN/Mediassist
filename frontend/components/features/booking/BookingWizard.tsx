"use client";

import Avatar from "@mui/material/Avatar";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useEffect, useState, type ReactNode } from "react";
import { BookingDialog } from "@/components/features/booking/BookingDialog";
import { SlotGrid } from "@/components/features/booking/SlotGrid";
import { AsyncContent, Card, Pill } from "@/components/ui";
import { useDoctor, useDoctors, useSpecialties } from "@/hooks/queries";
import type { Slot } from "@/types/api";

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <Card>
      <Stack direction="row" spacing={1.25} sx={{ alignItems: "center", mb: 2 }}>
        <Avatar sx={{ width: 26, height: 26, fontSize: 13, bgcolor: "primary.main" }}>{n}</Avatar>
        <Typography variant="h6" component="h2">
          {title}
        </Typography>
      </Stack>
      {children}
    </Card>
  );
}

/** Speciality -> doctor -> time, then a confirm dialog. */
export function BookingWizard() {
  const [spec, setSpec] = useState("");
  const [doctorId, setDoctorId] = useState("");
  const [pick, setPick] = useState<Slot | null>(null);

  const specialities = useSpecialties();
  const doctors = useDoctors({ specialty: spec }, { enabled: Boolean(spec) });
  const doctor = useDoctor(doctorId);

  // Defaults: first speciality, then first doctor of the chosen speciality.
  useEffect(() => {
    if (!spec && specialities.data?.[0]) setSpec(specialities.data[0].key);
  }, [spec, specialities.data]);
  useEffect(() => {
    // Only when the current doctor is not in the list: a background refresh (e.g. after a booking) must not reset the choice.
    if (doctors.data && !doctors.data.some((d) => d.id === doctorId)) setDoctorId(doctors.data[0]?.id ?? "");
  }, [doctors.data, doctorId]);
  useEffect(() => setPick(null), [doctorId]);

  function chooseSpeciality(key: string) {
    setSpec(key);
    setDoctorId("");
  }

  return (
    <Stack spacing={2.25}>
      <Step n={1} title="Speciality">
        <AsyncContent state={specialities}>
          {(items) => (
            <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1 }}>
              {items.map((s) => (
                <Pill key={s.key} active={spec === s.key} onClick={() => chooseSpeciality(s.key)}>
                  {s.icon} {s.name}
                </Pill>
              ))}
            </Stack>
          )}
        </AsyncContent>
      </Step>

      <Step n={2} title="Doctor">
        <AsyncContent state={doctors} isEmpty={(d) => d.length === 0} empty="No doctors in this speciality yet.">
          {(docs) => (
            <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1 }}>
              {docs.map((d) => (
                <Pill key={d.id} active={doctorId === d.id} onClick={() => setDoctorId(d.id)}>
                  {d.name} <small>· {d.location}</small>
                </Pill>
              ))}
            </Stack>
          )}
        </AsyncContent>
      </Step>

      <Step n={3} title="Time">
        <AsyncContent state={doctor}>
          {(doc) => <SlotGrid slots={doc.slots} selected={pick?.id} onPick={setPick} />}
        </AsyncContent>
      </Step>

      {pick && <BookingDialog slot={pick} onClose={() => setPick(null)} />}
    </Stack>
  );
}
