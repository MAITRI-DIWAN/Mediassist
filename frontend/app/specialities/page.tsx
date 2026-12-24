import { SpecialityGrid } from "@/components/features/specialities/SpecialityGrid";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Specialities · MediAssist Hospitals" };

export default function Specialities() {
  return (
    <>
      <PageHeader title="Specialities" subtitle="Choose a speciality to see its doctors and book an appointment." />
      <Section>
        <SpecialityGrid />
      </Section>
    </>
  );
}
