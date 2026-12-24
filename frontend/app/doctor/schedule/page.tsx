import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { ScheduleView } from "@/components/features/staff/ScheduleView";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "My schedule · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="My schedule" subtitle="Your open and booked slots." />
      <Section>
        <RequireAuth roles={["doctor"]}>
          <ScheduleView kind="doctor" />
        </RequireAuth>
      </Section>
    </>
  );
}
