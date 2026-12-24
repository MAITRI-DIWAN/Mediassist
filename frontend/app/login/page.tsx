import { Suspense } from "react";
import { LoginForm } from "@/components/features/auth/LoginForm";
import { PageHeader, Section, StateMessage } from "@/components/ui";

export const metadata = { title: "Sign in · MediAssist Hospitals" };

export default function LoginPage() {
  return (
    <>
      <PageHeader title="Sign in" subtitle="Book appointments, see your bookings and use the AI assistant." />
      <Section>
        <Suspense fallback={<StateMessage variant="loading" />}>
          <LoginForm />
        </Suspense>
      </Section>
    </>
  );
}
