"use client";

import { DoctorGrid } from "@/components/features/doctors/DoctorGrid";
import { AsyncContent } from "@/components/ui";
import { useDoctors } from "@/hooks/queries";

export function FeaturedDoctors({ count = 4 }: { count?: number }) {
  const doctors = useDoctors();
  return <AsyncContent state={doctors}>{(docs) => <DoctorGrid doctors={docs.slice(0, count)} />}</AsyncContent>;
}
