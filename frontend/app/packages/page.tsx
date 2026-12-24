import { PackageList } from "@/components/features/packages/PackageList";
import { PageHeader, Section } from "@/components/ui";

export const metadata = { title: "Health Packages · MediAssist Hospitals" };

export default function Packages() {
  return (
    <>
      <PageHeader title="Health packages" subtitle="Sample preventive check-ups (demo content and prices)." />
      <Section>
        <PackageList />
      </Section>
    </>
  );
}
