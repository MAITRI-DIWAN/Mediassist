import { AccountView } from "@/components/features/account/AccountView";
import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "My account · MediAssist Hospitals" };

export default function Account() {
  return (
    <>
      <PageHeader title="My account" subtitle="Change your password and manage two-factor sign-in." />
      <Section>
        <RequireAuth>
          <AccountView />
        </RequireAuth>
      </Section>
    </>
  );
}
