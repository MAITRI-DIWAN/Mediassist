import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { HandoffQueue } from "@/components/features/handoffs/HandoffQueue";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Handoffs · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="Handoffs" subtitle="Conversations the assistant passed to a person. Emergencies are listed first." />
      <Section>
        <RequireAuth roles={["staff", "admin"]}>
          <HandoffQueue />
        </RequireAuth>
      </Section>
    </>
  );
}
