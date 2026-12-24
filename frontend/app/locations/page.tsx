import { LocationList } from "@/components/features/locations/LocationList";
import { PageHeader, Section } from "@/components/ui";
import { EMERGENCY_NUMBER } from "@/lib/content";

export const metadata = { title: "Locations · MediAssist Hospitals" };

export default function Locations() {
  return (
    <>
      <PageHeader title="Our campuses" subtitle={`Emergency care is available 24x7. Call ${EMERGENCY_NUMBER} in an emergency.`} />
      <Section>
        <LocationList />
      </Section>
    </>
  );
}
