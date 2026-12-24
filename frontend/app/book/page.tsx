import { BookingWizard } from "@/components/features/booking/BookingWizard";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Book Appointment · MediAssist Hospitals" };

export default function Book() {
  return (
    <>
      <PageHeader
        title="Book an appointment"
        subtitle="Pick a speciality, a doctor and a time. Prefer to chat? Use the AI assistant at the bottom right."
      />
      <Section>
        <BookingWizard />
      </Section>
    </>
  );
}
