"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { DoctorFilters } from "@/components/features/doctors/DoctorFilters";
import { DoctorGrid } from "@/components/features/doctors/DoctorGrid";
import { AsyncContent } from "@/components/ui";
import { useDoctors, useSpecialties } from "@/hooks/queries";

/** Filters (kept in the URL) + doctor grid. Needs a <Suspense> boundary because of useSearchParams. */
export function DoctorsList() {
  const router = useRouter();
  const params = useSearchParams();
  const specialty = params.get("specialty") ?? "";
  const q = params.get("q") ?? "";
  const [text, setText] = useState(q);

  const specialities = useSpecialties();
  const doctors = useDoctors({ specialty, q });

  function go(next: { specialty?: string; q?: string }) {
    const qs = new URLSearchParams();
    const s = next.specialty ?? specialty;
    const query = next.q ?? q;
    if (s) qs.set("specialty", s);
    if (query) qs.set("q", query);
    const str = qs.toString();
    router.replace(`/doctors${str ? `?${str}` : ""}`);
  }

  return (
    <>
      <DoctorFilters
        text={text}
        onTextChange={setText}
        specialty={specialty}
        specialities={specialities.data ?? []}
        onSpecialtyChange={(key) => go({ specialty: key })}
        onSubmit={() => go({ q: text.trim() })}
      />
      <AsyncContent state={doctors} isEmpty={(d) => d.length === 0} empty="No doctors match your search.">
        {(docs) => <DoctorGrid doctors={docs} />}
      </AsyncContent>
    </>
  );
}
