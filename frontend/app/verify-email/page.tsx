import { VerifyEmail } from "@/components/features/auth/VerifyEmail";
import { FormPage } from "@/components/features/auth/FormPage";

export const metadata = { title: "Confirm e-mail · MediAssist Hospitals" };

export default function Page() {
  return (
    <FormPage title="Confirm e-mail" subtitle="One step left before you can sign in.">
      <VerifyEmail />
    </FormPage>
  );
}
