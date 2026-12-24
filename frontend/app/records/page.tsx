import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { RecordsView } from "@/components/features/records/RecordsView";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "My records · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="My records" subtitle="Your lab results, medicines, allergies and past visits." />
      <Section>
        <RequireAuth roles={["patient"]}>
          <RecordsView />
        </RequireAuth>
      </Section>
    </>
  );
}
