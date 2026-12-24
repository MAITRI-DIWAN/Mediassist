import { AppointmentsView } from "@/components/features/appointments/AppointmentsView";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "My Appointments · MediAssist Hospitals" };

export default function Appointments() {
  return (
    <>
      <PageHeader title="My appointments" subtitle="Anything the AI assistant books or cancels for you shows up here instantly." />
      <Section>
        <AppointmentsView />
      </Section>
    </>
  );
}
