import { Suspense } from "react";
import { RegisterForm } from "@/components/features/auth/RegisterForm";
import { PageHeader, Section, StateMessage } from "@/components/ui";

export const metadata = { title: "Create account · MediAssist Hospitals" };

export default function RegisterPage() {
  return (
    <>
      <PageHeader title="Create account" subtitle="A patient account is free and takes a minute." />
      <Section>
        <Suspense fallback={<StateMessage variant="loading" />}>
          <RegisterForm />
        </Suspense>
      </Section>
    </>
  );
}
