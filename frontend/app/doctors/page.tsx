import { Suspense } from "react";
import { DoctorsList } from "@/components/features/doctors/DoctorsList";
import { PageHeader, Section, StateMessage } from "@/components/ui";

export const metadata = { title: "Find a Doctor · MediAssist Hospitals" };

export default function Doctors() {
  return (
    <>
      <PageHeader title="Find a Doctor" subtitle="Search by name, speciality or condition." />
      <Section>
        <Suspense fallback={<StateMessage variant="loading" />}>
          <DoctorsList />
        </Suspense>
      </Section>
    </>
  );
}
