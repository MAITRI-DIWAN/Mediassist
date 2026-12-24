import { UsersAdmin } from "@/components/features/admin/UsersAdmin";
import { RequireAuth } from "@/components/features/auth/RequireAuth";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Accounts · MediAssist Hospitals" };

export default function Page() {
  return (
    <>
      <PageHeader title="Accounts" subtitle="Create and manage staff, doctor and admin accounts." />
      <Section>
        <RequireAuth roles={["admin"]}>
          <UsersAdmin />
        </RequireAuth>
      </Section>
    </>
  );
}
