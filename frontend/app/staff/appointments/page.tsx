import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { ScheduleView } from "@/components/features/staff/ScheduleView";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Bookings · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="Bookings" subtitle="Every booked appointment across the hospital." />
      <Section>
        <RequireAuth roles={["staff", "admin"]}>
          <ScheduleView kind="staff" />
        </RequireAuth>
      </Section>
    </>
  );
}
