import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { StaffBilling } from "@/components/features/billing/StaffBilling";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Invoices · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="Invoices" subtitle="Create invoices and record payments taken at the desk." />
      <Section>
        <RequireAuth roles={["staff", "admin"]}>
          <StaffBilling />
        </RequireAuth>
      </Section>
    </>
  );
}
