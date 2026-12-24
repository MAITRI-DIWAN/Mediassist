import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { PatientChart } from "@/components/features/doctor/PatientChart";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Patient · MediAssist Hospitals" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <>
      <PageHeader title="Patient records" subtitle="Only for patients who have an appointment with you." />
      <Section>
        <RequireAuth roles={["doctor"]}>
          <PatientChart patientId={id} />
        </RequireAuth>
      </Section>
    </>
  );
}
