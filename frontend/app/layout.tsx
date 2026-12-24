import type { Metadata } from "next";
import { AssistantWidget } from "@/components/features/assistant/AssistantWidget";
import { Footer } from "@/components/layout/Footer";
import { Header } from "@/components/layout/Header";
import { AppProviders } from "@/providers/AppProviders";

export const metadata: Metadata = {
  title: "MediAssist Hospitals",
  description: "AI-assisted hospital services: find a doctor, book appointments and get help any time (demo).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AppProviders>
          <Header />
          <main>{children}</main>
          <Footer />
          <AssistantWidget />
        </AppProviders>
      </body>
    </html>
  );
}
