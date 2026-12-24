import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { BillingView } from "@/components/features/billing/BillingView";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "My billing · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="My billing" subtitle="Your invoices and insurance cover." />
      <Section>
        <RequireAuth roles={["patient"]}>
          <BillingView />
        </RequireAuth>
      </Section>
    </>
  );
}
