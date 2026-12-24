import { Suspense, type ReactNode } from "react";
import { PageHeader, Section, StateMessage } from "@/components/ui";

/** A page that holds one centered form card (sign-in style pages). */
export function FormPage({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <>
      <PageHeader title={title} subtitle={subtitle} />
      <Section>
        <Suspense fallback={<StateMessage variant="loading" />}>{children}</Suspense>
      </Section>
    </>
  );
}
