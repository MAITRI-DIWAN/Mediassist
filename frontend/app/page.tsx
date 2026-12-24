import { AgentsSection } from "@/components/features/home/AgentsSection";
import { Hero } from "@/components/features/home/Hero";
import { LocationsTeaser } from "@/components/features/home/LocationsTeaser";
import { QuickActions } from "@/components/features/home/QuickActions";
import { FeaturedDoctors } from "@/components/features/doctors/FeaturedDoctors";
import { SpecialityGrid } from "@/components/features/specialities/SpecialityGrid";
import { Section } from "@/components/ui";

export default function Home() {
  return (
    <>
      <Hero />
      <QuickActions />
      <Section title="Our specialities" sub="Pick a speciality to see its doctors and open slots." href="/specialities">
        <SpecialityGrid limit={6} />
      </Section>
      <Section tone="alt" title="Meet our AI assistants" sub="Specialised agents handle the repetitive work. Humans stay in charge of care.">
        <AgentsSection />
      </Section>
      <Section title="Featured doctors" href="/doctors">
        <FeaturedDoctors />
      </Section>
      <Section tone="alt" title="Our campuses" href="/locations">
        <LocationsTeaser />
      </Section>
    </>
  );
}
